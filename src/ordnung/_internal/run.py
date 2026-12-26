"""Apply per-file settings, cache clean results and run optional formatters."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from dataclasses import dataclass
from itertools import batched
from typing import TYPE_CHECKING, Protocol

from ordnung._internal.adapters.cache import FileState, NoCache
from ordnung._internal.adapters.formatters import FormatterError, FormatterName, find_formatter
from ordnung._internal.config.loader import ConfigLoader
from ordnung._internal.reorder import ReorderResult, reorder
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from concurrent.futures import Future
    from pathlib import Path

    from ordnung._internal.adapters.discovery import FileSelection
    from ordnung._internal.adapters.formatters import Formatter
    from ordnung._internal.config.resolver import ResolvedConfig

_BATCH_SIZE = 64


class CleanFileCache(Protocol):
    """Only files with no changes or diagnostics can bypass analysis."""

    def is_clean(self, state: FileState, /) -> bool:
        """Check the content and settings digest."""
        ...

    def remember_clean(self, state: FileState, /) -> None:
        """Record a successful check for the current run."""
        ...

    def save(self) -> None:
        """Persist the collected digests."""
        ...


@dataclass(frozen=True, slots=True)
class FileResult:
    """The original bytes, analysis outcome and final bytes available for writing."""

    path: Path
    original: bytes
    reordered: ReorderResult
    formatted: bytes

    @property
    def changed(self) -> bool:
        """Whether writing would change the original file."""
        return self.formatted != self.original

    @property
    def clean(self) -> bool:
        """Whether a later run can skip analysis without losing diagnostics."""
        return not self.changed and not self.reordered.has_issues


@dataclass(frozen=True, slots=True, kw_only=True)
class FileError:
    """A recoverable error with optional one-based source coordinates."""

    path: Path
    reason: str
    line: int | None = None
    column: int | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    """Process files in discovery order. The caller decides when to write the changes."""

    loader: ConfigLoader
    formatter: FormatterName | None
    cache: CleanFileCache

    def reorder_files(self, selection: FileSelection) -> Iterator[FileResult | FileError]:
        """Validate all configurations and formatter availability before reading source files."""
        inputs = [self._input(path) for path in self.loader.find_files(selection)]
        formatters = {name: find_formatter(name) for name in dict.fromkeys(target.formatter for target in inputs)}

        # Keep the process pool across batches. A single cache miss needs no worker process.
        with ExitStack() as stack:
            pool = None
            for batch in batched(inputs, _BATCH_SIZE):
                jobs = [self._job(target, target.path.read_bytes()) for target in batch]
                if pool is None and sum(not job.cached for job in jobs) > 1:
                    pool = stack.enter_context(ProcessPoolExecutor())

                futures = [
                    pool.submit(reorder, job.original, job.target.config.settings) if pool and not job.cached else None
                    for job in jobs
                ]
                for job, future in zip(jobs, futures, strict=True):
                    yield self._outcome(job, future, formatters[job.target.formatter])

        self.cache.save()

    def reorder_source(self, path: Path, source: bytes) -> FileResult | FileError:
        """Process stdin or editor text without reading or writing a source file."""
        target = self._input(path)
        job = self._job(target, source)
        outcome = self._outcome(job, None, find_formatter(target.formatter))
        self.cache.save()
        return outcome

    def _input(self, path: Path) -> _FileInput:
        config_file = self.loader.find(path)
        config = config_file.resolve_for(path)
        return _FileInput(path, config_file.root, config, self.formatter or config.formatter)

    def _job(self, target: _FileInput, original: bytes) -> _Job:
        state = FileState.from_source(target.root, target.path, settings=target.config.encoded, source=original)
        return _Job(target, original, state, self.cache.is_clean(state))

    def _outcome(
        self, job: _Job, future: Future[ReorderResult] | None, formatter: Formatter | None
    ) -> FileResult | FileError:
        path = job.target.path
        if job.cached:
            return FileResult(path, job.original, ReorderResult(job.original, ()), job.original)

        try:  # noqa: WPS229 - convert only source and formatter failures to file diagnostics
            analysis = future.result() if future else reorder(job.original, job.target.config.settings)
            output = analysis.output
            if output != job.original and formatter is not None:
                output = formatter.format(output, path)
        except SourceError as error:
            return FileError(path=path, reason=error.reason, line=error.line, column=error.column + 1)
        except FormatterError as error:
            return FileError(path=path, reason=str(error))

        outcome = FileResult(path, job.original, analysis, output)
        if outcome.clean:
            self.cache.remember_clean(job.state)

        return outcome


def analyze_document(path: Path, source: bytes) -> FileResult | None:
    """Check editor text without disk writes, cached results or an external formatter."""
    loader = ConfigLoader()
    if loader.excludes(path):
        return None

    run = Run(loader=loader, formatter=FormatterName.NONE, cache=NoCache())
    outcome = run.reorder_source(path, source)
    return outcome if isinstance(outcome, FileResult) else None


@dataclass(frozen=True, slots=True)
class _FileInput:
    path: Path
    root: Path
    config: ResolvedConfig
    formatter: FormatterName


@dataclass(frozen=True, slots=True)
class _Job:
    target: _FileInput
    original: bytes
    state: FileState
    cached: bool
