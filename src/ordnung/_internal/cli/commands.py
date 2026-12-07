"""The command line: `ordnung check`, `ordnung format` and the commands around them."""

from __future__ import annotations

import io
import sys
import tokenize
import traceback
from dataclasses import dataclass, fields
from difflib import unified_diff
from functools import cache
from operator import attrgetter
from pathlib import Path
from typing import Any, override

import click
import msgspec

import ordnung
from ordnung._internal.app.run import FileError, ReorderedFile, Run, Selection
from ordnung._internal.cli.report import (
    RULES,
    OutputFormat,
    Violation,
    render_groups,
    render_statistics,
    render_violations,
)
from ordnung._internal.config.files import ConfigError, ConfigFiles
from ordnung._internal.outside.cache import Cache, NoCache
from ordnung._internal.outside.formatters import FormatterName, FormatterNotFoundError

_ISSUES = "https://github.com/eugeneliukindev/ordnung/issues"
_OK = 0
_VIOLATIONS = 1  # a violation left, or a module that would change
_ERROR = 2  # a module that is no Python, a wrong argument, a bug


class _RunError(click.ClickException):
    """A config ordnung cannot take, or a formatter it cannot find: the run stops before it writes a file."""

    exit_code = _ERROR


def main() -> None:
    """Run the command line; the one place a bug of ordnung is reported, with exit code 2."""
    try:
        commands()
    except Exception:  # noqa: BLE001 - every bug ends here, reported
        click.echo(traceback.format_exc(), err=True)
        click.echo(f"ordnung crashed: this is a bug of ordnung, please report it at {_ISSUES}", err=True)
        sys.exit(_ERROR)


class _Commands(click.Group):
    """The commands of ordnung: a config ordnung cannot take stops any of them, with exit code 2."""

    @override
    def invoke(self, ctx: click.Context) -> Any:
        try:
            return super().invoke(ctx)
        except (ConfigError, FormatterNotFoundError) as error:
            raise _RunError(str(error)) from error


@click.group(cls=_Commands, context_settings={"help_option_names": ["-h", "--help"]})
def commands() -> None:
    """Put the members of Python files and classes in the order you configure."""


@dataclass(frozen=True, slots=True, kw_only=True)
class _Common:
    """The options of both `check` and `format`, but those that pick the files."""

    stdin_filename: Path | None
    config: Path | None
    formatter: FormatterName | None  # in place of the formatter of the config
    show_settings: Path | None
    show_files: bool
    quiet: bool
    verbose: bool
    cache: bool  # whether a file found in order before is left unread


class _FilesCommand(click.Command):
    """A command that reads and reorders files, as `check` and `format`: their shared options, and the run they share.

    Its callback takes the options, the files reordered and how many could not be, then its own options; under
    `--show-settings` or `--show-files` it is not called at all.
    """

    @override
    def invoke(self, ctx: click.Context) -> Any:
        given = ctx.params
        selection = Selection(**{field.name: given.pop(field.name) for field in fields(Selection)})
        options = _Common(**{field.name: given.pop(field.name) for field in fields(_Common)})

        config_files = ConfigFiles(options.config)
        if _shown_instead(options, config_files, selection):
            return None
        reordered, errors = _reordered_files(options, config_files, selection)
        if self.callback is None:  # pragma: no cover  # each command of ordnung has one
            raise AssertionError(self.name)
        return self.callback(options, reordered, errors, **given)


def _shared_parameters() -> list[click.Parameter]:
    """The options `check` and `format` share, the paths among them."""
    return [
        click.Argument(["paths"], nargs=-1, type=click.Path(exists=True, path_type=Path)),
        click.Option(["--exclude"], multiple=True, help="A pattern of what to leave out, in place of the config's."),
        click.Option(["--extend-exclude"], multiple=True, help="A pattern of what to leave out, besides the config's."),
        click.Option(["--force-exclude"], is_flag=True, help="Leave out the excluded files even when named outright."),
        click.Option(
            ["--stdin-filename"],
            type=click.Path(path_type=Path),
            help="Read the code from stdin, as the file of this path, and write it to stdout.",
        ),
        click.Option(
            ["--config"],
            type=click.Path(exists=True, dir_okay=False, path_type=Path),
            help="Take this file of the config for every file, in place of the nearest one.",
        ),
        click.Option(
            ["--formatter"],
            type=click.Choice(FormatterName, case_sensitive=False),
            help="Put the files ordnung changed through this formatter, in place of the one of the config.",
        ),
        click.Option(
            ["--show-settings"],
            type=click.Path(path_type=Path),
            help="Print the settings that apply to this file, and stop.",
        ),
        click.Option(["--show-files"], is_flag=True, help="List the files the command would read, and stop."),
        click.Option(["-q", "--quiet"], is_flag=True, help="Print the violations and the diffs alone."),
        click.Option(["-v", "--verbose"], is_flag=True, help="Print each file as it is read."),
        click.Option(
            ["--no-cache", "cache"],
            is_flag=True,
            flag_value=False,
            default=True,
            help="Read every file, also those found in order before.",
        ),
    ]


@commands.command(cls=_FilesCommand, params=_shared_parameters())
@click.option("--fix", is_flag=True, help="Reorder the files.")
@click.option("--diff", is_flag=True, help="Print what --fix would change, and change nothing.")
@click.option("--exit-non-zero-on-fix", is_flag=True, help="Exit with 1 when --fix changed a file.")
@click.option(
    "--output-format",
    type=click.Choice(OutputFormat, case_sensitive=False),
    default=OutputFormat.FULL,
    help="How to print the violations.",
)
@click.option("--statistics", "show_statistics", is_flag=True, help="Print the count of the violations of each code.")
def check(  # noqa: PLR0913, WPS211, WPS216, WPS231 - the options of click, a parameter each
    options: _Common,
    reordered: list[ReorderedFile],
    errors: int,
    *,
    fix: bool,
    diff: bool,
    exit_non_zero_on_fix: bool,
    output_format: OutputFormat,
    show_statistics: bool,
) -> None:
    """Report the members out of order; with --fix, reorder them."""
    violations = sorted(
        (
            Violation(path=_shown(reordered_file.path), move=move, text=_line(reordered_file.source, move.line))
            for reordered_file in reordered
            for move in reordered_file.reordered.moves
        ),
        key=attrgetter("path", "move.line", "move.column"),
    )
    changed = [reordered_file for reordered_file in reordered if reordered_file.changed]

    if diff:
        click.echo("".join(_diff(reordered_file) for reordered_file in changed), nl=False)
    elif fix:
        _write(reordered, options)

    if show_statistics:
        click.echo(render_statistics(violations), nl=False)
    elif (violations or not options.quiet) and not (fix and options.stdin_filename is not None):
        click.echo(render_violations(violations, output_format, fixable=not fix and not diff), nl=False)

    fixed_and_told = fix and exit_non_zero_on_fix and bool(changed)
    sys.exit(_exit_code(errors=errors, violations=(bool(violations) and not fix) or fixed_and_told))


@commands.command(name="format", cls=_FilesCommand, params=_shared_parameters())
@click.option("--check", "check_only", is_flag=True, help="Change nothing; exit with 1 when a file would change.")
@click.option("--diff", is_flag=True, help="Print the diff and change nothing; exit with 1 when a file would change.")
def format_(
    options: _Common,
    reordered: list[ReorderedFile],
    errors: int,
    *,
    check_only: bool,
    diff: bool,
) -> None:
    """Reorder the files and report how many changed."""
    changed = [reordered_file for reordered_file in reordered if reordered_file.changed]

    if diff:
        click.echo("".join(_diff(reordered_file) for reordered_file in changed), nl=False)
    elif check_only:
        click.echo("".join(f"Would reformat: {_shown(reordered_file.path)}\n" for reordered_file in changed), nl=False)
    else:
        _write(reordered, options)

    if not options.quiet and options.stdin_filename is None:
        unchanged = _count(len(reordered) - len(changed))
        if diff or check_only:
            # under --diff stdout holds the diff alone, as a patch to apply
            click.echo(f"{_count(len(changed))} would be reformatted, {unchanged} already formatted", err=diff)
        else:
            click.echo(f"{_count(len(changed))} reformatted, {unchanged} left unchanged")

    sys.exit(_exit_code(errors=errors, violations=(diff or check_only) and bool(changed)))


@commands.command()
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--config",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Take this file of the config, in place of the nearest one.",
)
def groups(path: Path, config: Path | None) -> None:
    """Show the group of each member of a file, and why a member stays where its group does not put it."""
    source = path.read_bytes()
    run = Run(ConfigFiles(config), formatter=FormatterName.NONE, cache=NoCache())

    outcome = run.reorder([(path, source)])[0]
    if isinstance(outcome, FileError):
        _echo_error(outcome)
        sys.exit(_ERROR)
    click.echo(
        render_groups(_shown(path), outcome.reordered.placements, text_of=lambda line: _line(source, line)), nl=False
    )


@commands.command()
@click.argument("code")
def rule(code: str) -> None:
    """Explain a code of a violation, such as ORD002."""
    found = next((each for each in RULES if each.code == code.upper()), None)

    if found is None:
        codes = ", ".join(each.code for each in RULES)
        message = f"no rule {code}; the rules are {codes}"
        raise click.BadParameter(message, param_hint="CODE")
    click.echo(f"{found.code}: {found.summary}\n\n{click.wrap_text(found.explanation, preserve_paragraphs=True)}")


@commands.command()
def version() -> None:
    """Print the version of ordnung."""
    click.echo(f"ordnung {ordnung.__version__}")


def _shown_instead(options: _Common, config_files: ConfigFiles, selection: Selection) -> bool:
    """Print the settings of a file or the files to read, when asked to; whether it printed either."""
    if options.show_settings is not None:
        found = config_files.find(options.show_settings)
        source = "the defaults" if found.source is None else _shown(found.source)
        click.echo(f"# the settings of {_shown(options.show_settings)}, from {source}")
        table = msgspec.structs.replace(found.for_file(options.show_settings).table, file_overrides=())  # applied above
        click.echo(msgspec.toml.encode(table).decode(), nl=False)
        return True

    if options.show_files:
        files = Run(config_files, formatter=None, cache=NoCache()).files(selection)
        click.echo("".join(f"{_shown(path)}\n" for path in files), nl=False)
        return True

    return False


def _reordered_files(
    options: _Common,
    config_files: ConfigFiles,
    selection: Selection,
) -> tuple[list[ReorderedFile], int]:
    """The files read and reordered, each by its own config, and how many of them could not be."""
    run = Run(
        config_files, formatter=options.formatter, cache=Cache(ordnung.__version__) if options.cache else NoCache()
    )
    if options.stdin_filename is None:
        sources = [(path, path.read_bytes()) for path in run.files(selection)]
    else:
        sources = [(options.stdin_filename, sys.stdin.buffer.read())]

    reordered: list[ReorderedFile] = []
    for outcome in run.reorder(sources):
        if options.verbose:
            click.echo(f"Reading {_shown(outcome.path)}", err=True)

        if isinstance(outcome, ReorderedFile):
            reordered.append(outcome)
        else:
            _echo_error(outcome)

    return reordered, len(sources) - len(reordered)


def _echo_error(error: FileError) -> None:
    """A file ordnung could not reorder, on stderr: `path:line:column: error: reason`, the place when it is known."""
    place = "" if error.line is None else f":{error.line}:{error.column}"
    click.echo(f"{_shown(error.path)}{place}: error: {error.reason}", err=True)


def _write(reordered: list[ReorderedFile], options: _Common) -> None:
    """Write the files that changed; from stdin, write the code to stdout, changed or not."""
    if options.stdin_filename is not None:
        for reordered_file in reordered:
            click.echo(reordered_file.output, nl=False)
        return

    for reordered_file in reordered:
        if reordered_file.changed:
            reordered_file.path.write_bytes(reordered_file.output)


def _diff(reordered_file: ReorderedFile) -> str:
    shown = _shown(reordered_file.path)
    # by lines without their ends: a file of `\r\n` prints as the rest of the output
    lines = unified_diff(
        _text(reordered_file.source).splitlines(),
        _text(reordered_file.output).splitlines(),
        fromfile=shown,
        tofile=shown,
        lineterm="",
    )
    return "".join(f"{line}\n" for line in lines)


def _exit_code(*, errors: int, violations: bool) -> int:
    if errors:
        return _ERROR
    return _VIOLATIONS if violations else _OK


def _shown(path: Path) -> str:
    """A path as the user reads it: from the working directory when under it."""
    absolute = path.absolute()
    return absolute.relative_to(Path.cwd()).as_posix() if absolute.is_relative_to(Path.cwd()) else path.as_posix()


def _text(source: bytes) -> str:
    encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
    return source.decode(encoding)


def _line(source: bytes, number: int) -> str:
    lines = _lines(source)
    return lines[number - 1] if number <= len(lines) else ""


@cache
def _lines(source: bytes) -> tuple[str, ...]:
    """The lines of a source as text, read once for all the violations of a file."""
    return tuple(_text(source).splitlines())


def _count(files: int) -> str:
    noun = "file" if files == 1 else "files"
    return f"{files} {noun}"
