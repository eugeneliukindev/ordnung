"""A run of ordnung over files: each read by its own config, reordered in parallel, and put through its formatter."""

from __future__ import annotations

import concurrent.futures  # noqa: WPS301 - `futures` alone tells nothing
import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING

from ordnung._internal.core.reorder import reorder
from ordnung._internal.outside.files import Files
from ordnung._internal.outside.formatters import FormatterError, find_formatter
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.config.files import ConfigFiles
    from ordnung._internal.core.results import Reordered
    from ordnung._internal.outside.formatters import Formatter, FormatterName


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Selection:
    """The files a run reads: those under some paths, but what the patterns of the configs and the run leave out."""

    paths: tuple[Path, ...]  # `.` when there is none
    exclude: tuple[str, ...]  # in place of `exclude` of each config, when there is one
    extend_exclude: tuple[str, ...]
    force_exclude: bool  # a file left out even when it is named outright


@dataclasses.dataclass(frozen=True, slots=True)
class ReorderedFile:
    """A file reordered: its source as read, what the core made of it, and the code to write."""

    path: Path
    source: bytes
    reordered: Reordered
    output: bytes  # the reordered source, through the formatter when one is set and the order changed

    @property
    def changed(self) -> bool:
        """Whether reordering changed the file."""
        return self.output != self.source


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class FileError:
    """A file ordnung could not reorder, and why; the other files of the run go on."""

    path: Path
    reason: str
    line: int | None = None  # from 1, where the source fails to parse
    column: int | None = None  # from 1


class Run:
    """A run of ordnung: the files it reads, and each of them reordered by the settings of its config."""

    __slots__ = ("_config_files", "_formatter")

    def __init__(self, config_files: ConfigFiles, *, formatter: FormatterName | None) -> None:
        """Take where the configs come from, and the formatter of every file in place of that of its config."""
        self._config_files = config_files
        self._formatter = formatter

    def files(self, selection: Selection) -> list[Path]:
        """The files under the paths, each path leaving out what its config excludes."""
        found: list[Path] = []
        for path in selection.paths or (Path(),):
            config_file = self._config_files.find(path)
            exclude = (*(selection.exclude or config_file.table.exclude), *config_file.table.extend_exclude)
            files = Files(
                (*exclude, *selection.extend_exclude),
                root=config_file.root,
                gitignore=config_file.table.respect_gitignore,
            )
            found += files.find((path,), force_exclude=selection.force_exclude)

        return found

    def reorder(  # noqa: WPS210 - the files, their settings and their formatters, side by side
        self,
        sources: Sequence[tuple[Path, bytes]],
    ) -> list[ReorderedFile | FileError]:
        """Each file reordered, or why it could not be, in the order of `sources`.

        The formatters are found before any file is reordered: one that is missing raises `FormatterNotFoundError`, and
        no file is reordered. The files run in parallel, in processes, as libcst holds the GIL; one file runs in place,
        with no process to start, as an editor asks.
        """
        builders = [self._config_files.find(path).for_file(path) for path, _ in sources]
        names = [self._formatter or builder.table.formatter for builder in builders]
        formatters = {name: find_formatter(name) for name in set(names)}

        pool = concurrent.futures.ProcessPoolExecutor if len(sources) > 1 else concurrent.futures.ThreadPoolExecutor
        with pool() as executor:
            futures = [
                executor.submit(reorder, source, builder.settings())
                for (_, source), builder in zip(sources, builders, strict=True)
            ]
            return [
                _outcome(path, source, future, formatters[name])
                for (path, source), name, future in zip(sources, names, futures, strict=True)
            ]


def _outcome(
    path: Path,
    source: bytes,
    future: concurrent.futures.Future[Reordered],
    formatter: Formatter | None,
) -> ReorderedFile | FileError:
    """A file reordered, formatted when the order changed and a formatter is set; or why it could not be."""
    try:
        reordered = future.result()
    except SourceError as error:
        return FileError(path=path, reason=error.reason, line=error.line, column=error.column + 1)

    if reordered.source == source or formatter is None:
        return ReorderedFile(path, source, reordered, reordered.source)
    try:
        return ReorderedFile(path, source, reordered, formatter.format(reordered.source, path))
    except FormatterError as error:
        return FileError(path=path, reason=str(error))
