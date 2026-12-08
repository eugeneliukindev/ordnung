"""A run of ordnung over files: each read by its own config, reordered in parallel, and put through its formatter."""

from __future__ import annotations

from concurrent.futures import Executor, Future, ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from ordnung._internal.adapters.cache import FileState
from ordnung._internal.adapters.formatters import FormatterError, find_formatter
from ordnung._internal.reorder import ReorderResult, reorder
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.adapters.formatters import Formatter, FormatterName
    from ordnung._internal.config.builder import FileSettings
    from ordnung._internal.config.loader import ConfigFiles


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


@dataclass(frozen=True, slots=True, kw_only=True)
class Selection:
    """The files a run reads: those under some paths, but what the patterns of the configs and the run leave out."""

    # `.` when there is none
    paths: tuple[Path, ...]
    exclude: tuple[str, ...]
    extend_exclude: tuple[str, ...]
    force_exclude: bool


@dataclass(frozen=True, slots=True)
class FileResult:
    """A file reordered: its source as read, what reordering made of it, and the code to write."""

    path: Path
    source: bytes
    reordered: ReorderResult
    # the reordered source, through the formatter when one is set and the order changed
    output: bytes

    @property
    def changed(self) -> bool:
        """Whether reordering changed the file."""
        return self.output != self.source

    @property
    def in_order(self) -> bool:
        """Whether the file was in order as it was read: nothing moved, nothing changed."""
        return not self.changed and not self.reordered.moves


@dataclass(frozen=True, slots=True, kw_only=True)
class FileError:
    """A file ordnung could not reorder, and why; the other files of the run go on."""

    path: Path
    reason: str
    # from 1, where the source fails to parse
    line: int | None = None
    # from 1
    column: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    """A run of ordnung: the files it reads, and each of them reordered by the settings of its config."""

    config_files: ConfigFiles
    # the formatter of every file, in place of that of its config
    formatter: FormatterName | None
    cache: InOrderCache

    def find_files(self, selection: Selection) -> list[Path]:
        """The files under the paths, each path leaving out what its config excludes."""
        found: list[Path] = []
        for path in selection.paths or (Path(),):
            config_file = self.config_files.find(path)
            finder = config_file.file_finder(exclude=selection.exclude, extend_exclude=selection.extend_exclude)
            found += finder.find((path,), force_exclude=selection.force_exclude)

        return found

    def excludes(self, path: Path) -> bool:
        """Whether the config of a file leaves it out, even named outright.

        Raises `ConfigError` for a config ordnung cannot take.
        """
        finder = self.config_files.find(path).file_finder(exclude=(), extend_exclude=())
        return not any(finder.find((path,), force_exclude=True))

    def reorder(self, sources: Sequence[tuple[Path, bytes]]) -> list[FileResult | FileError]:
        """Each file reordered, or why it could not be, in the order of `sources`.

        The formatters are found before any file is reordered: one that is missing raises `FormatterNotFoundError`, and
        no file is reordered. A file the cache knows in order is not read. The others run in parallel, in processes,
        as reading Python holds the GIL; one file runs in place, with no process to start, as an editor asks.
        """
        jobs = [self._job(path, source) for path, source in sources]
        formatters = {job.formatter: find_formatter(job.formatter) for job in jobs}

        with _pool_for(sum(not job.known_in_order for job in jobs)) as executor:
            futures = [
                None if job.known_in_order else executor.submit(reorder, job.source, job.settings.build())
                for job in jobs
            ]
            outcomes = [
                _in_order(job) if future is None else _outcome(job, future, formatters[job.formatter])
                for job, future in zip(jobs, futures, strict=True)
            ]

        self._remember_in_order(jobs, outcomes)
        return outcomes

    def _job(self, path: Path, source: bytes) -> _Job:
        config_file = self.config_files.find(path)
        settings = config_file.for_file(path)
        state = FileState.from_source(config_file.root, path, settings=settings.encoded, source=source)
        return _Job(
            state=state,
            source=source,
            settings=settings,
            formatter=self.formatter or settings.table.formatter,
            known_in_order=self.cache.knows_in_order(state),
        )

    def _remember_in_order(self, jobs: Sequence[_Job], outcomes: Sequence[FileResult | FileError]) -> None:
        for job, outcome in zip(jobs, outcomes, strict=True):
            if isinstance(outcome, FileResult) and outcome.in_order:
                self.cache.remember_in_order(job.state)
        self.cache.save()


@dataclass(frozen=True, slots=True, kw_only=True)
class _Job:
    """A file to reorder: as it is, the settings it is read by, its formatter, and whether the cache knows it in order."""

    state: FileState
    source: bytes
    settings: FileSettings
    formatter: FormatterName
    known_in_order: bool


def _pool_for(files: int) -> Executor:
    """Processes for several files, as reading Python holds the GIL; a thread for one, with no process to start."""
    return ProcessPoolExecutor() if files > 1 else ThreadPoolExecutor()


def _in_order(job: _Job) -> FileResult:
    """A file the cache knows in order, as reordering would find it: unchanged, with nothing moved."""
    return FileResult(job.state.path, job.source, ReorderResult(job.source, ()), job.source)


def _outcome(
    job: _Job,
    future: Future[ReorderResult],
    formatter: Formatter | None,
) -> FileResult | FileError:
    """A file reordered, formatted when the order changed and a formatter is set; or why it could not be."""
    path, source = job.state.path, job.source
    try:
        reordered = future.result()
    except SourceError as error:
        return FileError(path=path, reason=error.reason, line=error.line, column=error.column + 1)

    if reordered.source == source or formatter is None:
        return FileResult(path, source, reordered, reordered.source)
    try:
        return FileResult(path, source, reordered, formatter.format(reordered.source, path))
    except FormatterError as error:
        return FileError(path=path, reason=str(error))
