"""A run of ordnung over files: each read by its own config, reordered in parallel, and put through its formatter."""

from __future__ import annotations

import concurrent.futures
import dataclasses
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import msgspec

from ordnung._internal.core.reorder import reorder
from ordnung._internal.core.results import Reordered
from ordnung._internal.outside.cache import FileState
from ordnung._internal.outside.files import Files
from ordnung._internal.outside.formatters import FormatterError, find_formatter
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.config.builder import SettingsBuilder
    from ordnung._internal.config.files import ConfigFiles
    from ordnung._internal.outside.formatters import Formatter, FormatterName


class InOrderCache(Protocol):
    """The files a run found in order before: such a file, as it was then, is not read again."""

    def knows_in_order(self, state: FileState, /) -> bool:
        """Whether the file was in order when it was as it is now."""
        ...

    def remember_in_order(self, state: FileState, /) -> None:
        """Note the file as in order as it is now; `save` keeps it for the next run."""
        ...

    def save(self) -> None:
        """Keep what was remembered for the next run."""
        ...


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

    @property
    def in_order(self) -> bool:
        """Whether the file was in order as it was read: nothing moved, nothing changed."""
        return not self.changed and not self.reordered.moves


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

    def __init__(
        self,
        config_files: ConfigFiles,
        *,
        formatter: FormatterName | None,
        cache: InOrderCache,
    ) -> None:
        """Take where the configs come from, the formatter of every file in place of that of its config, the cache."""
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

    def reorder(self, sources: Sequence[tuple[Path, bytes]]) -> list[ReorderedFile | FileError]:
        """Each file reordered, or why it could not be, in the order of `sources`.

        The formatters are found before any file is reordered: one that is missing raises `FormatterNotFoundError`, and
        no file is reordered. A file the cache knows in order is not read. The others run in parallel, in processes,
        as reading Python holds the GIL; one file runs in place, with no process to start, as an editor asks.
        """
        jobs = [self._job(path, source) for path, source in sources]
        formatters = {job.formatter: find_formatter(job.formatter) for job in jobs}

        with _pool_for(sum(not job.known_in_order for job in jobs)) as executor:
            futures = [
                None if job.known_in_order else executor.submit(reorder, job.source, job.builder.build())
                for job in jobs
            ]
            outcomes = [
                _in_order(job) if future is None else _outcome(job, future, formatters[job.formatter])
                for job, future in zip(jobs, futures, strict=True)
            ]

        self._remember_in_order(jobs, outcomes)
        return outcomes

    def _job(self, path: Path, source: bytes) -> _Job:
        config_file = self._config_files.find(path)
        builder = config_file.for_file(path)
        state = FileState.of(config_file.root, path, settings=msgspec.json.encode(builder.table), source=source)
        return _Job(
            state=state,
            source=source,
            builder=builder,
            formatter=self._formatter or builder.table.formatter,
            known_in_order=self._cache.knows_in_order(state),
        )

    def _remember_in_order(self, jobs: Sequence[_Job], outcomes: Sequence[ReorderedFile | FileError]) -> None:
        for job, outcome in zip(jobs, outcomes, strict=True):
            if isinstance(outcome, ReorderedFile) and outcome.in_order:
                self._cache.remember_in_order(job.state)
        self._cache.save()


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _Job:
    """A file to reorder: as it is, the settings it is read by, its formatter, and whether the cache knows it in order."""

    state: FileState
    source: bytes
    builder: SettingsBuilder
    formatter: FormatterName
    known_in_order: bool


def _pool_for(files: int) -> concurrent.futures.Executor:
    """Processes for several files, as reading Python holds the GIL; a thread for one, with no process to start."""
    return concurrent.futures.ProcessPoolExecutor() if files > 1 else concurrent.futures.ThreadPoolExecutor()


def _in_order(job: _Job) -> ReorderedFile:
    """A file the cache knows in order, as reordering would find it: unchanged, with nothing moved."""
    return ReorderedFile(job.state.path, job.source, Reordered(job.source, ()), job.source)


def _outcome(
    job: _Job,
    future: concurrent.futures.Future[Reordered],
    formatter: Formatter | None,
) -> ReorderedFile | FileError:
    """A file reordered, formatted when the order changed and a formatter is set; or why it could not be."""
    path, source = job.state.path, job.source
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
