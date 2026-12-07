"""A run of ordnung over files: each read by its own config, reordered in parallel, and put through its formatter."""

from __future__ import annotations

import concurrent.futures  # noqa: WPS301 - `futures` alone tells nothing
import dataclasses
import hashlib
from pathlib import Path
from typing import TYPE_CHECKING

import msgspec

from ordnung._internal.core.reorder import reorder
from ordnung._internal.core.results import Reordered
from ordnung._internal.outside.files import Files
from ordnung._internal.outside.formatters import FormatterError, find_formatter
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.config.builder import SettingsBuilder
    from ordnung._internal.config.files import ConfigFiles
    from ordnung._internal.outside.cache import Cache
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

    __slots__ = ("_cache", "_config_files", "_formatter")

    def __init__(self, config_files: ConfigFiles, *, formatter: FormatterName | None, cache: Cache | None) -> None:
        """Take where the configs come from, the formatter of every file in place of that of its config, the cache.

        With no cache, each file is read.
        """
        self._config_files = config_files
        self._formatter = formatter
        self._cache = cache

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
        no file is reordered. A file the cache holds in order is not read. The others run in parallel, in processes,
        as libcst holds the GIL; one file runs in place, with no process to start, as an editor asks.
        """
        jobs = [self._job(path, source) for path, source in sources]
        names = [self._formatter or job.builder.table.formatter for job in jobs]
        formatters = {name: find_formatter(name) for name in set(names)}

        to_read = sum(not job.in_order for job in jobs)
        pool = concurrent.futures.ProcessPoolExecutor if to_read > 1 else concurrent.futures.ThreadPoolExecutor
        with pool() as executor:
            futures = [
                None if job.in_order else executor.submit(reorder, job.source, job.builder.settings()) for job in jobs
            ]
            outcomes = [
                ReorderedFile(job.path, job.source, Reordered(job.source, ()), job.source)
                if future is None
                else _outcome(job.path, job.source, future, formatters[name])
                for job, name, future in zip(jobs, names, futures, strict=True)
            ]

        self._remember(jobs, outcomes)
        return outcomes

    def _job(self, path: Path, source: bytes) -> _Job:
        config_file = self._config_files.find(path)
        builder = config_file.for_file(path)
        fingerprint = hashlib.sha256(b"\0".join((msgspec.json.encode(builder.table), source))).hexdigest()
        return _Job(
            path=path,
            source=source,
            root=config_file.root,
            builder=builder,
            fingerprint=fingerprint,
            in_order=self._cache is not None and self._cache.holds(config_file.root, path, fingerprint),
        )

    def _remember(self, jobs: Sequence[_Job], outcomes: Sequence[ReorderedFile | FileError]) -> None:
        """Note in the cache each file that was in order, and save it."""
        if self._cache is None:
            return

        for job, outcome in zip(jobs, outcomes, strict=True):
            if isinstance(outcome, ReorderedFile) and not outcome.changed and not outcome.reordered.moves:
                self._cache.remember(job.root, job.path, job.fingerprint)
        self._cache.save()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _Job:
    """A file to reorder, with its settings, and whether the cache holds it in order as it is."""

    path: Path
    source: bytes
    root: Path  # of its config, where its cache lives
    builder: SettingsBuilder
    fingerprint: str  # of its settings and its source
    in_order: bool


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
