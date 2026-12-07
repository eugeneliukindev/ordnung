"""The command line: `ordnung check`, `ordnung format` and the commands around them."""

from __future__ import annotations

import dataclasses
import difflib
import io
import operator
import sys
import tokenize
import traceback
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

import click
import msgspec

import ordnung
from ordnung._internal.app.run import ReorderedFile, Run, Selection
from ordnung._internal.cli.report import (
    RULES,
    OutputFormat,
    Violation,
    render_groups,
    render_statistics,
    render_violations,
)
from ordnung._internal.config.documents import ConfigError
from ordnung._internal.config.files import ConfigFiles
from ordnung._internal.core.reorder import reorder
from ordnung._internal.outside.cache import Cache, NoCache
from ordnung._internal.outside.formatters import (
    FormatterName,
    FormatterNotFoundError,
)
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from collections.abc import Callable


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


def _common_options[**P, R](command: Callable[P, R]) -> Callable[P, R]:
    """The options `check` and `format` share, the paths among them."""
    options = (
        click.argument("paths", nargs=-1, type=click.Path(exists=True, path_type=Path)),
        click.option("--exclude", multiple=True, help="A pattern of what to leave out, in place of the config's."),
        click.option("--extend-exclude", multiple=True, help="A pattern of what to leave out, besides the config's."),
        click.option("--force-exclude", is_flag=True, help="Leave out the excluded files even when named outright."),
        click.option(
            "--stdin-filename",
            type=click.Path(path_type=Path),
            help="Read the code from stdin, as the file of this path, and write it to stdout.",
        ),
        click.option(
            "--config",
            type=click.Path(exists=True, dir_okay=False, path_type=Path),
            help="Take this file of the config for every file, in place of the nearest one.",
        ),
        click.option(
            "--formatter",
            type=click.Choice(FormatterName, case_sensitive=False),
            help="Put the files ordnung changed through this formatter, in place of the one of the config.",
        ),
        click.option(
            "--show-settings",
            type=click.Path(path_type=Path),
            help="Print the settings that apply to this file, and stop.",
        ),
        click.option("--show-files", is_flag=True, help="List the files the command would read, and stop."),
        click.option("-q", "--quiet", is_flag=True, help="Print the violations and the diffs alone."),
        click.option("-v", "--verbose", is_flag=True, help="Print each file as it is read."),
        click.option("--no-cache", is_flag=True, help="Read every file, also those found in order before."),
    )

    for option in reversed(options):
        command = option(command)
    return command


@commands.command()
@_common_options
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
    paths: tuple[Path, ...],
    exclude: tuple[str, ...],
    extend_exclude: tuple[str, ...],
    *,
    force_exclude: bool,
    stdin_filename: Path | None,
    config: Path | None,
    formatter: FormatterName | None,
    show_settings: Path | None,
    show_files: bool,
    quiet: bool,
    verbose: bool,
    no_cache: bool,
    fix: bool,
    diff: bool,
    exit_non_zero_on_fix: bool,
    output_format: OutputFormat,
    show_statistics: bool,
) -> None:
    """Report the members out of order; with --fix, reorder them."""
    options = _Common(
        paths=paths,
        exclude=exclude,
        extend_exclude=extend_exclude,
        force_exclude=force_exclude,
        stdin_filename=stdin_filename,
        config=config,
        formatter=formatter,
        quiet=quiet,
        verbose=verbose,
        cache=not no_cache,
    )

    config_files = ConfigFiles(config)
    if _shown_instead(options, config_files, show_settings=show_settings, show_files=show_files):
        return

    reordered, errors = _reordered_files(options, config_files)

    violations = sorted(
        (
            Violation(path=_shown(reordered_file.path), move=move, text=_line(reordered_file.source, move.line))
            for reordered_file in reordered
            for move in reordered_file.reordered.moves
        ),
        key=operator.attrgetter("path", "move.line", "move.column"),
    )
    changed = [reordered_file for reordered_file in reordered if reordered_file.changed]

    if diff:
        click.echo("".join(_diff(reordered_file) for reordered_file in changed), nl=False)
    elif fix:
        _write(reordered, options)

    if show_statistics:
        click.echo(render_statistics(violations), nl=False)
    elif (violations or not quiet) and not (fix and stdin_filename is not None):
        click.echo(render_violations(violations, output_format, fixable=not fix and not diff), nl=False)

    fixed_and_told = fix and exit_non_zero_on_fix and bool(changed)
    sys.exit(_exit_code(errors=errors, violations=(bool(violations) and not fix) or fixed_and_told))


@commands.command(name="format")
@_common_options
@click.option("--check", "check_only", is_flag=True, help="Change nothing; exit with 1 when a file would change.")
@click.option("--diff", is_flag=True, help="Print the diff and change nothing; exit with 1 when a file would change.")
def format_(  # noqa: PLR0913, WPS211, WPS216, WPS231 - the options of click, a parameter each
    paths: tuple[Path, ...],
    exclude: tuple[str, ...],
    extend_exclude: tuple[str, ...],
    *,
    force_exclude: bool,
    stdin_filename: Path | None,
    config: Path | None,
    formatter: FormatterName | None,
    show_settings: Path | None,
    show_files: bool,
    quiet: bool,
    verbose: bool,
    no_cache: bool,
    check_only: bool,
    diff: bool,
) -> None:
    """Reorder the files and report how many changed."""
    options = _Common(
        paths=paths,
        exclude=exclude,
        extend_exclude=extend_exclude,
        force_exclude=force_exclude,
        stdin_filename=stdin_filename,
        config=config,
        formatter=formatter,
        quiet=quiet,
        verbose=verbose,
        cache=not no_cache,
    )

    config_files = ConfigFiles(config)
    if _shown_instead(options, config_files, show_settings=show_settings, show_files=show_files):
        return

    reordered, errors = _reordered_files(options, config_files)
    changed = [reordered_file for reordered_file in reordered if reordered_file.changed]

    if diff:
        click.echo("".join(_diff(reordered_file) for reordered_file in changed), nl=False)
    elif check_only:
        click.echo("".join(f"Would reformat: {_shown(reordered_file.path)}\n" for reordered_file in changed), nl=False)
    else:
        _write(reordered, options)

    if not quiet and stdin_filename is None:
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

    try:
        reordered = reorder(source, ConfigFiles(config).find(path).for_file(path).build())
    except SourceError as error:
        shown, line, column = _shown(path), error.line, error.column + 1
        click.echo(f"{shown}:{line}:{column}: error: {error.reason}", err=True)
        sys.exit(_ERROR)

    click.echo(render_groups(_shown(path), reordered.placements, text_of=lambda line: _line(source, line)), nl=False)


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


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _Common:
    """The options of both `check` and `format`."""

    paths: tuple[Path, ...]
    exclude: tuple[str, ...]
    extend_exclude: tuple[str, ...]
    force_exclude: bool

    stdin_filename: Path | None
    config: Path | None
    formatter: FormatterName | None  # in place of the formatter of the config

    quiet: bool
    verbose: bool
    cache: bool  # whether a file found in order before is left unread


def _shown_instead(
    options: _Common,
    config_files: ConfigFiles,
    *,
    show_settings: Path | None,
    show_files: bool,
) -> bool:
    """Print the settings of a file or the files to read, when asked to; whether it printed either."""
    if show_settings is not None:
        found = config_files.find(show_settings)
        source = "the defaults" if found.source is None else _shown(found.source)
        click.echo(f"# the settings of {_shown(show_settings)}, from {source}")
        table = msgspec.structs.replace(found.for_file(show_settings).table, file_overrides=())  # applied above
        click.echo(msgspec.toml.encode(table).decode(), nl=False)
        return True

    if show_files:
        click.echo(
            "".join(
                f"{_shown(path)}\n"
                for path in Run(config_files, formatter=None, cache=NoCache()).files(_selection_of(options))
            ),
            nl=False,
        )
        return True

    return False


def _reordered_files(options: _Common, config_files: ConfigFiles) -> tuple[list[ReorderedFile], int]:
    """The files read and reordered, each by its own config, and how many of them could not be."""
    run = Run(
        config_files, formatter=options.formatter, cache=Cache(ordnung.__version__) if options.cache else NoCache()
    )
    if options.stdin_filename is None:
        sources = [(path, path.read_bytes()) for path in run.files(_selection_of(options))]
    else:
        sources = [(options.stdin_filename, sys.stdin.buffer.read())]

    reordered: list[ReorderedFile] = []
    for outcome in run.reorder(sources):
        if options.verbose:
            click.echo(f"Reading {_shown(outcome.path)}", err=True)

        if isinstance(outcome, ReorderedFile):
            reordered.append(outcome)
            continue

        place = "" if outcome.line is None else f":{outcome.line}:{outcome.column}"
        click.echo(f"{_shown(outcome.path)}{place}: error: {outcome.reason}", err=True)

    return reordered, len(sources) - len(reordered)


def _selection_of(options: _Common) -> Selection:
    return Selection(
        paths=options.paths,
        exclude=options.exclude,
        extend_exclude=options.extend_exclude,
        force_exclude=options.force_exclude,
    )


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
    lines = difflib.unified_diff(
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
    lines = _text(source).splitlines()
    return lines[number - 1] if number <= len(lines) else ""


def _count(files: int) -> str:
    noun = "file" if files == 1 else "files"
    return f"{files} {noun}"
