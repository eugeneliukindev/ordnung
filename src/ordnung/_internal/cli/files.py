"""The files a command reads and reorders, by the options `check` and `format` share."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import click
import msgspec

from ordnung import __version__
from ordnung._internal.adapters.cache import Cache, NoCache
from ordnung._internal.cli.report import display_path
from ordnung._internal.config.loader import ConfigFiles
from ordnung._internal.run import FileError, FileResult, Run, Selection

if TYPE_CHECKING:
    from pathlib import Path

    from ordnung._internal.adapters.formatters import FormatterName


@dataclass(frozen=True, slots=True)
class FileResults:
    """The files a command reordered, and how many it could not."""

    files: list[FileResult]
    errors: int

    @property
    def changed(self) -> list[FileResult]:
        """The files reordering changed."""
        return [file_result for file_result in self.files if file_result.changed]


@dataclass(frozen=True, slots=True, kw_only=True)
class CommandFiles:
    """The files a command reads, by the options `check` and `format` share, each by the name of its parameter of click.

    It finds the files under the paths or reads stdin, reorders each by its own config, tells on stderr a file it
    cannot, and writes the files back or to stdout.
    """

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

    def show_instead(self) -> bool:
        """Print the settings of a file or the files to read, when asked to; whether it printed either."""
        if self.show_settings is not None:
            found = ConfigFiles(self.config).find(self.show_settings)
            source = "the defaults" if found.source is None else display_path(found.source)
            click.echo(f"# the settings of {display_path(self.show_settings)}, from {source}")
            # the overrides are laid in already: printed again, they would read as set twice
            table = msgspec.structs.replace(found.for_file(self.show_settings).table, file_overrides=())
            click.echo(msgspec.toml.encode(table).decode(), nl=False)
            return True

        if self.show_files:
            files = Run(config_files=ConfigFiles(self.config), formatter=None, cache=NoCache()).find_files(
                self._selection()
            )
            click.echo("".join(f"{display_path(path)}\n" for path in files), nl=False)
            return True

        return False

    def reorder(self) -> FileResults:
        """Read the files, or stdin, and reorder each by its own config; a file that cannot be is told on stderr."""
        cache = Cache(__version__) if self.cache else NoCache()
        run = Run(config_files=ConfigFiles(self.config), formatter=self.formatter, cache=cache)
        if self.stdin_filename is None:
            sources = [(path, path.read_bytes()) for path in run.find_files(self._selection())]
        else:
            sources = [(self.stdin_filename, sys.stdin.buffer.read())]

        files: list[FileResult] = []
        for outcome in run.reorder(sources):
            if self.verbose:
                click.echo(f"Reading {display_path(outcome.path)}", err=True)

            if isinstance(outcome, FileResult):
                files.append(outcome)
            else:
                _echo_error(outcome)

        return FileResults(files, errors=len(sources) - len(files))

    def write(self, file_results: FileResults) -> None:
        """Write the files that changed; from stdin, write the code to stdout, changed or not."""
        if self.stdin_filename is not None:
            for file_result in file_results.files:
                click.echo(file_result.output, nl=False)
            return

        for file_result in file_results.changed:
            file_result.path.write_bytes(file_result.output)

    def _selection(self) -> Selection:
        return Selection(
            paths=self.paths,
            exclude=self.exclude,
            extend_exclude=self.extend_exclude,
            force_exclude=self.force_exclude,
        )


def _echo_error(error: FileError) -> None:
    """A file ordnung could not reorder, on stderr: `path:line:column: error: reason`, the place when it is known."""
    place = "" if error.line is None else f":{error.line}:{error.column}"
    click.echo(f"{display_path(error.path)}{place}: error: {error.reason}", err=True)
