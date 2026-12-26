"""Shared file, formatter and output options for CLI commands."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import click

from ordnung import __version__
from ordnung._internal.adapters.cache import Cache, NoCache
from ordnung._internal.adapters.discovery import FileSelection
from ordnung._internal.cli.report import display_path
from ordnung._internal.config.loader import ConfigLoader
from ordnung._internal.run import FileError, FileResult, Run

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from ordnung._internal.adapters.formatters import FormatterName


@dataclass(frozen=True, slots=True)
class RunResult:
    """Results needed for diagnostics or output, plus counts including skipped files."""

    files: list[FileResult]
    errors: int
    successful: int

    @property
    def changed(self) -> list[FileResult]:
        """The files reordering changed."""
        return [file_result for file_result in self.files if file_result.changed]


@dataclass(frozen=True, slots=True, kw_only=True)
class CommandOptions:
    """Translate shared Click options into one run and handle terminal input and output."""

    paths: tuple[Path, ...]
    exclude: tuple[str, ...] = ()
    extend_exclude: tuple[str, ...] = ()
    force_exclude: bool = False

    stdin_filename: Path | None = None
    config: Path | None = None
    formatter: FormatterName | None = None

    show_settings: Path | None = None
    show_files: bool = False
    quiet: bool = False
    verbose: bool = False
    cache: bool = True

    def inspect(self) -> bool:
        """Handle inspection flags without opening source files."""
        if self.show_settings is not None:
            self._show_settings(self.show_settings)
            return True

        if self.show_files:
            paths = ConfigLoader(self.config).find_files(self._selection())
            click.echo("".join(f"{display_path(path)}\n" for path in paths), nl=False)
            return True

        return False

    def reorder(self, *, include_clean: bool = False) -> RunResult:
        """Collect results for output while releasing clean files as soon as possible."""
        cache = Cache(__version__) if self.cache else NoCache()
        run = Run(loader=ConfigLoader(self.config), formatter=self.formatter, cache=cache)
        retain_all = include_clean or self.stdin_filename is not None
        files: list[FileResult] = []
        errors = 0
        successful = 0

        for outcome in self._read(run):
            if isinstance(outcome, FileError):
                _echo_error(outcome)
                errors += 1
                continue

            successful += 1
            if retain_all or not outcome.clean:
                files.append(outcome)

        return RunResult(files, errors, successful)

    def write(self, report: RunResult) -> None:
        """Write the files that changed; from stdin, write the code to stdout, changed or not."""
        if self.stdin_filename is not None:
            for file_result in report.files:
                click.echo(file_result.formatted, nl=False)
            return

        for file_result in report.changed:
            file_result.path.write_bytes(file_result.formatted)

    def _show_settings(self, path: Path) -> None:
        found = ConfigLoader(self.config).find(path)
        source = "the defaults" if found.source is None else display_path(found.source)
        rendered = found.resolve_for(path).to_toml()

        click.echo(f"# the settings of {display_path(path)}, from {source}")
        click.echo(rendered, nl=False)

    def _read(self, run: Run) -> Iterator[FileResult | FileError]:
        if self.stdin_filename is None:
            outcomes = run.reorder_files(self._selection())
        else:
            outcomes = iter((run.reorder_source(self.stdin_filename, sys.stdin.buffer.read()),))

        for outcome in outcomes:
            if self.verbose:
                click.echo(f"Reading {display_path(outcome.path)}", err=True)
            yield outcome

    def _selection(self) -> FileSelection:
        return FileSelection(
            paths=self.paths,
            exclude=self.exclude,
            extend_exclude=self.extend_exclude,
            force_exclude=self.force_exclude,
        )


def _echo_error(error: FileError) -> None:
    """A file ordnung could not reorder, on stderr: `path:line:column: error: reason`, the place when it is known."""
    place = "" if error.line is None else f":{error.line}:{error.column}"
    click.echo(f"{display_path(error.path)}{place}: error: {error.reason}", err=True)
