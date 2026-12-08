"""The command line: `ordnung check`, `ordnung format` and the commands around them, each from its options to its exit."""

from __future__ import annotations

import sys
import traceback
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Any, override

import click

from ordnung import __version__
from ordnung._internal.adapters.formatters import FormatterName, FormatterNotFoundError
from ordnung._internal.cli.files import CommandFiles
from ordnung._internal.cli.report import (
    FormatMode,
    OutputFormat,
    display_path,
    find_violations_in_files,
    render_diff,
    render_format_summary,
    render_groups,
    render_statistics,
    render_violations,
)
from ordnung._internal.config.loader import ConfigError
from ordnung._internal.violations import RULES

_ISSUES = "https://github.com/eugeneliukindev/ordnung/issues"


class ExitCode(IntEnum):
    """How a command ends."""

    OK = 0
    # a violation left, or a module that would change
    VIOLATIONS = 1
    ERROR = 2


class _RunError(click.ClickException):
    """A config ordnung cannot take, or a formatter it cannot find: the run stops before it writes a file."""

    exit_code = ExitCode.ERROR.value


class CheckMode(StrEnum):
    """What `ordnung check` does with the members out of order."""

    REPORT = "report"
    FIX = "fix"
    DIFF = "diff"

    @classmethod
    def from_flags(cls, *, fix: bool, diff: bool) -> CheckMode:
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


def _shared_parameters() -> list[click.Parameter]:
    """The options `check` and `format` share, each a field of `CommandFiles`; made anew for each command."""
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


@commands.command(params=_shared_parameters())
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
    if files.show_instead():
        return

    mode = CheckMode.from_flags(fix=fix, diff=diff)
    file_results = files.reorder()
    violations = find_violations_in_files(file_results.files)
    if mode is CheckMode.DIFF:
        click.echo(render_diff(file_results.changed), nl=False)
    elif mode is CheckMode.FIX:
        files.write(file_results)

    if statistics:
        click.echo(render_statistics(violations), nl=False)
    elif (violations or not files.quiet) and not (mode is CheckMode.FIX and files.stdin_filename is not None):
        click.echo(render_violations(violations, output_format, fixable=mode is CheckMode.REPORT), nl=False)

    # under --fix what it fixes is no longer left: the fix itself is told, when asked, and a mistake of a comment
    unfixable = any(not violation.fixable for violation in violations)
    fixed_and_told = exit_non_zero_on_fix and bool(file_results.changed)
    left = fixed_and_told or unfixable if mode is CheckMode.FIX else bool(violations)
    sys.exit(_exit_code(errors=file_results.errors, left=left))


@commands.command(name="format", params=_shared_parameters())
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
    if files.show_instead():
        return

    mode = FormatMode.from_flags(check=check_only, diff=diff)
    file_results = files.reorder()
    if mode is FormatMode.DIFF:
        click.echo(render_diff(file_results.changed), nl=False)
    elif mode is FormatMode.CHECK:
        click.echo(
            "".join(f"Would reformat: {display_path(changed.path)}\n" for changed in file_results.changed), nl=False
        )
    else:
        files.write(file_results)

    if not files.quiet and files.stdin_filename is None:
        changed = len(file_results.changed)
        summary = render_format_summary(changed, len(file_results.files) - changed, mode)
        # under --diff stdout holds the patch alone
        click.echo(summary, nl=False, err=mode is FormatMode.DIFF)

    left = mode is not FormatMode.WRITE and bool(file_results.changed)
    sys.exit(_exit_code(errors=file_results.errors, left=left))


@commands.command()
@click.argument("paths", nargs=-1, required=True, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--config",
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
    help="Take this file of the config, in place of the nearest one.",
)
def groups(paths: tuple[Path, ...], config: Path | None) -> None:
    """Show the group of each member of the files, and why a member stays where its group does not put it."""
    files = CommandFiles(paths=paths, config=config, formatter=FormatterName.NONE, cache=False)

    file_results = files.reorder()
    shown_files = (
        render_groups(file_result.path, file_result.source, file_result.reordered.placements)
        for file_result in file_results.files
    )
    click.echo("\n".join(shown_files), nl=False)
    if file_results.errors:
        sys.exit(ExitCode.ERROR)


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
def server() -> None:
    """Run the language server an editor talks to over stdin and stdout; it needs ordnung[lsp]."""
    try:
        from ordnung._internal.cli.server import serve  # noqa: PLC0415 - pygls is an extra, imported once asked for
    except ModuleNotFoundError as error:
        if (error.name or "").partition(".")[0] not in {"pygls", "lsprotocol"}:
            raise
        message = "the language server needs pygls: install ordnung[lsp]"
        raise _RunError(message) from error
    serve()


@commands.command()
def version() -> None:
    """Print the version of ordnung."""
    click.echo(f"ordnung {__version__}")


def _exit_code(*, errors: int, left: bool) -> ExitCode:
    """Errors first, then whether something is left to the user: a violation, or a file that would change."""
    if errors:
        return ExitCode.ERROR
    return ExitCode.VIOLATIONS if left else ExitCode.OK
