"""The command line: `ordnung check`, `ordnung format` and the commands around them, each from its options to its exit."""

from __future__ import annotations

import sys
import traceback
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, Any, override

import click

from ordnung import __version__
from ordnung._internal.cli.files import CommandFiles
from ordnung._internal.cli.report import (
    RULES,
    FormatMode,
    OutputFormat,
    render_diff,
    render_format_summary,
    render_groups,
    render_statistics,
    render_violations,
    shown,
    violations_of,
)
from ordnung._internal.config.files import ConfigError
from ordnung._internal.outside.formatters import FormatterName, FormatterNotFoundError

if TYPE_CHECKING:
    from collections.abc import Callable

_ISSUES = "https://github.com/eugeneliukindev/ordnung/issues"


class ExitCode(IntEnum):
    """How a command ends."""

    OK = 0
    VIOLATIONS = 1  # a violation left, or a module that would change
    ERROR = 2  # a module that is no Python, a wrong argument, a bug


class _RunError(click.ClickException):
    """A config ordnung cannot take, or a formatter it cannot find: the run stops before it writes a file."""

    exit_code = ExitCode.ERROR.value


class CheckMode(StrEnum):
    """What `ordnung check` does with the members out of order."""

    REPORT = "report"
    FIX = "fix"
    DIFF = "diff"  # changes nothing, prints what `--fix` would change; it wins over `--fix`

    @classmethod
    def of(cls, *, fix: bool, diff: bool) -> CheckMode:
        """The mode of the flags of `check`: `--diff` wins over `--fix`, as it changes nothing."""
        if diff:
            return cls.DIFF
        return cls.FIX if fix else cls.REPORT


def main() -> None:
    """Run the command line; the one place a bug of ordnung is reported, with exit code 2."""
    try:
        commands()
    except Exception:  # noqa: BLE001 - every bug ends here, reported
        click.echo(traceback.format_exc(), err=True)
        click.echo(f"ordnung crashed: this is a bug of ordnung, please report it at {_ISSUES}", err=True)
        sys.exit(ExitCode.ERROR)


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


def _shared_options[**P, R](command: Callable[P, R]) -> Callable[P, R]:
    """The options `check` and `format` share, each a field of `CommandFiles`."""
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
        click.option(
            "--no-cache",
            "cache",
            is_flag=True,
            flag_value=False,
            default=True,
            help="Read every file, also those found in order before.",
        ),
    )

    for option in reversed(options):
        command = option(command)
    return command


@commands.command()
@_shared_options
@click.option("--fix", is_flag=True, help="Reorder the files.")
@click.option("--diff", is_flag=True, help="Print what --fix would change, and change nothing.")
@click.option("--exit-non-zero-on-fix", is_flag=True, help="Exit with 1 when --fix changed a file.")
@click.option(
    "--output-format",
    type=click.Choice(OutputFormat, case_sensitive=False),
    default=OutputFormat.FULL,
    help="How to print the violations.",
)
@click.option("--statistics", is_flag=True, help="Print the count of the violations of each code.")
def check(  # noqa: WPS211, WPS216, WPS231 - the options of click, a branch for each mode and output
    *,
    fix: bool,
    diff: bool,
    exit_non_zero_on_fix: bool,
    output_format: OutputFormat,
    statistics: bool,
    **shared: Any,  # noqa: ANN401 - click passes each option by its name
) -> None:
    """Report the members out of order; with --fix, reorder them."""
    files = CommandFiles(**shared)
    if files.shown_instead():
        return

    mode = CheckMode.of(fix=fix, diff=diff)
    reordered = files.reorder()
    violations = violations_of(reordered.files)
    if mode is CheckMode.DIFF:
        click.echo(render_diff(reordered.changed), nl=False)
    elif mode is CheckMode.FIX:
        files.write(reordered)

    if statistics:
        click.echo(render_statistics(violations), nl=False)
    elif (violations or not files.quiet) and not (mode is CheckMode.FIX and files.stdin_filename is not None):
        click.echo(render_violations(violations, output_format, fixable=mode is CheckMode.REPORT), nl=False)

    # under --fix nothing is left: only the fix itself is told, when asked
    left = exit_non_zero_on_fix and bool(reordered.changed) if mode is CheckMode.FIX else bool(violations)
    sys.exit(_exit_code(errors=reordered.errors, left=left))


@commands.command(name="format")
@_shared_options
@click.option("--check", "check_only", is_flag=True, help="Change nothing; exit with 1 when a file would change.")
@click.option("--diff", is_flag=True, help="Print the diff and change nothing; exit with 1 when a file would change.")
def format_(
    *,
    check_only: bool,
    diff: bool,
    **shared: Any,  # noqa: ANN401 - click passes each option by its name
) -> None:
    """Reorder the files and report how many changed."""
    files = CommandFiles(**shared)
    if files.shown_instead():
        return

    mode = FormatMode.of(check=check_only, diff=diff)
    reordered = files.reorder()
    if mode is FormatMode.DIFF:
        click.echo(render_diff(reordered.changed), nl=False)
    elif mode is FormatMode.CHECK:
        click.echo("".join(f"Would reformat: {shown(changed.path)}\n" for changed in reordered.changed), nl=False)
    else:
        files.write(reordered)

    if not files.quiet and files.stdin_filename is None:
        changed = len(reordered.changed)
        summary = render_format_summary(changed, len(reordered.files) - changed, mode)
        click.echo(summary, nl=False, err=mode is FormatMode.DIFF)  # under --diff stdout holds the patch alone

    left = mode is not FormatMode.WRITE and bool(reordered.changed)
    sys.exit(_exit_code(errors=reordered.errors, left=left))


@commands.command()
@click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option(
    "--config",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Take this file of the config, in place of the nearest one.",
)
def groups(path: Path, config: Path | None) -> None:
    """Show the group of each member of a file, and why a member stays where its group does not put it."""
    files = CommandFiles(paths=(path,), config=config, formatter=FormatterName.NONE, cache=False)

    reordered = files.reorder()
    if reordered.errors:
        sys.exit(ExitCode.ERROR)
    reordered_file = reordered.files[0]  # the one file named
    click.echo(render_groups(reordered_file.path, reordered_file.source, reordered_file.reordered.placements), nl=False)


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
    click.echo(f"ordnung {__version__}")


def _exit_code(*, errors: int, left: bool) -> ExitCode:
    """Errors first, then whether something is left to the user: a violation, or a file that would change."""
    if errors:
        return ExitCode.ERROR
    return ExitCode.VIOLATIONS if left else ExitCode.OK
