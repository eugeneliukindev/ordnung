"""The files a command reads and reorders, by the options `check` and `format` share."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING

import click
import msgspec

from ordnung import __version__
from ordnung._internal.app.run import FileError, ReorderedFile, Run, Selection
from ordnung._internal.cli.report import shown
from ordnung._internal.config.files import ConfigFiles
from ordnung._internal.outside.cache import Cache, NoCache

if TYPE_CHECKING:
    from pathlib import Path

    from ordnung._internal.outside.formatters import FormatterName


@dataclass(frozen=True, slots=True)
class ReorderedFiles:
    """The files a command reordered, and how many it could not."""

    files: list[ReorderedFile]
    errors: int

    @property
    def changed(self) -> list[ReorderedFile]:
        """The files reordering changed."""
        return [reordered_file for reordered_file in self.files if reordered_file.changed]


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
    formatter: FormatterName | None = None  # in place of the formatter of the config

    show_settings: Path | None = None
    show_files: bool = False
    quiet: bool = False
    verbose: bool = False
    cache: bool = True  # whether a file found in order before is left unread

    def shown_instead(self) -> bool:
        """Print the settings of a file or the files to read, when asked to; whether it printed either."""
        if self.show_settings is not None:
            found = ConfigFiles(self.config).find(self.show_settings)
            source = "the defaults" if found.source is None else shown(found.source)
            click.echo(f"# the settings of {shown(self.show_settings)}, from {source}")
            table = msgspec.structs.replace(
                found.for_file(self.show_settings).table, file_overrides=()
            )  # laid in above
            click.echo(msgspec.toml.encode(table).decode(), nl=False)
            return True

        if self.show_files:
            files = Run(ConfigFiles(self.config), formatter=None, cache=NoCache()).files(self._selection())
            click.echo("".join(f"{shown(path)}\n" for path in files), nl=False)
            return True

        return False

    def reorder(self) -> ReorderedFiles:
        """Read the files, or stdin, and reorder each by its own config; a file that cannot be is told on stderr."""
        cache = Cache(__version__) if self.cache else NoCache()
        run = Run(ConfigFiles(self.config), formatter=self.formatter, cache=cache)
        if self.stdin_filename is None:
            sources = [(path, path.read_bytes()) for path in run.files(self._selection())]
        else:
            sources = [(self.stdin_filename, sys.stdin.buffer.read())]

        files: list[ReorderedFile] = []
        for outcome in run.reorder(sources):
            if self.verbose:
                click.echo(f"Reading {shown(outcome.path)}", err=True)

            if isinstance(outcome, ReorderedFile):
                files.append(outcome)
            else:
                _echo_error(outcome)

        return ReorderedFiles(files, errors=len(sources) - len(files))

    def write(self, reordered: ReorderedFiles) -> None:
        """Write the files that changed; from stdin, write the code to stdout, changed or not."""
        if self.stdin_filename is not None:
            for reordered_file in reordered.files:
                click.echo(reordered_file.output, nl=False)
            return

        for reordered_file in reordered.changed:
            reordered_file.path.write_bytes(reordered_file.output)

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
    click.echo(f"{shown(error.path)}{place}: error: {error.reason}", err=True)
