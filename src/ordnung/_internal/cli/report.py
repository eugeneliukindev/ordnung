"""What the commands print: the violations, their codes and formats, the diffs, the groups and the paths."""

from __future__ import annotations

import json
from collections import Counter
from difflib import unified_diff
from enum import StrEnum
from itertools import groupby
from operator import attrgetter, itemgetter
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict, assert_never

from ordnung._internal.diagnostics import RULES, Violation, decode_source, describe, find_violations, line_at
from ordnung._internal.domain.body import Barrier
from ordnung._internal.domain.planner import GroupedMember

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.body import Owner
    from ordnung._internal.domain.planner import Hold, Placement
    from ordnung._internal.run import FileResult


class FormatMode(StrEnum):
    """What `ordnung format` does with the files it reorders."""

    WRITE = "write"
    CHECK = "check"
    DIFF = "diff"

    @classmethod
    def from_flags(cls, *, check: bool, diff: bool) -> FormatMode:
        """The mode of the flags of `format`: `--diff` wins over `--check`, as it tells more."""
        if diff:
            return cls.DIFF
        return cls.CHECK if check else cls.WRITE


class OutputFormat(StrEnum):
    """How `ordnung check` prints the violations."""

    FULL = "full"
    CONCISE = "concise"
    GITHUB = "github"
    JSON = "json"


class _JsonViolation(TypedDict):
    """A violation as `--output-format json` prints it, the column from 1."""

    code: str
    message: str
    filename: str
    line: int
    column: int


def render_violations(violations: Sequence[Violation], output_format: OutputFormat, *, fixable: bool) -> str:
    """The violations in the format asked for, the summary of `full` and `concise` included.

    `fixable` says whether the summary offers `--fix`: not once the violations were fixed.
    """
    match output_format:
        case OutputFormat.JSON:
            dumped = json.dumps([_as_json(violation) for violation in violations], indent=2)
            return f"{dumped}\n"
        case OutputFormat.GITHUB:
            return "".join(f"::error {_github_place(violation)}::{violation.message}\n" for violation in violations)
        case OutputFormat.FULL | OutputFormat.CONCISE:
            lines: list[str] = []
            for violation in violations:
                lines.append(f"{_place(violation)}: {violation.code} {violation.message}")
                if output_format is OutputFormat.FULL:
                    number = violation.line
                    lines += [f"{number:>6} | {violation.text}", ""]

            lines += _summary(violations, fixable=fixable)
            return "".join(f"{line}\n" for line in lines)
        case _:  # pragma: no cover  # each format has a case above
            assert_never(output_format)


def find_violations_in_files(files: Sequence[FileResult]) -> list[Violation]:
    """The violations of the files, by path, line and column."""
    violations = [
        violation
        for file_result in files
        for violation in find_violations(display_path(file_result.path), file_result.original, file_result.reordered)
    ]
    return sorted(violations, key=attrgetter("path", "line", "column"))


def render_diff(files: Sequence[FileResult]) -> str:
    """The unified diff of each file, from its source to the code to write."""
    diffs: list[str] = []
    for file_result in files:
        path = display_path(file_result.path)
        # by lines without their ends: a file of `\r\n` prints as the rest of the output
        lines = unified_diff(
            decode_source(file_result.original).splitlines(),
            decode_source(file_result.formatted).splitlines(),
            fromfile=path,
            tofile=path,
            lineterm="",
        )
        diffs += [f"{line}\n" for line in lines]
    return "".join(diffs)


def render_format_summary(changed: int, unchanged: int, mode: FormatMode) -> str:
    """How many files `ordnung format` changed and left, or would."""
    if mode is FormatMode.WRITE:
        return f"{_count(changed)} reformatted, {_count(unchanged)} left unchanged\n"
    return f"{_count(changed)} would be reformatted, {_count(unchanged)} already formatted\n"


def display_path(path: Path) -> str:
    """A path as the user reads it: from the working directory when under it."""
    absolute = path.absolute()
    return absolute.relative_to(Path.cwd()).as_posix() if absolute.is_relative_to(Path.cwd()) else path.as_posix()


def render_statistics(violations: Sequence[Violation]) -> str:
    """The count of the violations of each code, most first, then by code."""
    counts = Counter(violation.code for violation in violations)
    summaries = {rule.code: rule.summary for rule in RULES}
    ranked = sorted(counts.items(), key=lambda found: (-found[1], found[0]))
    return "".join(f"{count:>5}\t{code}\t{summaries[code]}\n" for code, count in ranked)


def render_groups(path: Path, source: bytes, placements: Sequence[Placement]) -> str:
    """The members of a file under their bodies, each with its group, and why it stays where its group does not put it.

    A barrier, which has no name, goes by its line of the source.
    """
    names = _names(placements, source)
    widths = (
        max((len(_group_name(placement.member)) for placement in placements), default=0),
        max((len(name) for name in names), default=0),
    )

    bodies = [(placement.owner, placement.order_name) for placement in placements]
    lines = [display_path(path)]
    for (owner, order_name), rows in groupby(zip(bodies, placements, names, strict=True), key=itemgetter(0)):
        lines.append(f"  {_body_name(owner, order_name)}")
        lines += [_row(placement, name, widths) for _, placement, name in rows]

    return "".join(f"{line}\n" for line in lines)


def _place(violation: Violation) -> str:
    """Where a violation is, as `path:line:column`, the column from 1."""
    path, line, column = violation.path, violation.line, violation.column + 1
    return f"{path}:{line}:{column}"


def _github_place(violation: Violation) -> str:
    """Where a violation is, as an annotation of GitHub Actions takes it."""
    code, path, line, column = violation.code, violation.path, violation.line, violation.column + 1
    return f"title=ordnung ({code}),file={path},line={line},col={column}"


def _summary(violations: Sequence[Violation], *, fixable: bool) -> list[str]:
    if not violations:
        return ["All checks passed!"]

    count = len(violations)
    noun = "error" if count == 1 else "errors"
    found = f"Found {count} {noun}."
    can_fix = sum(violation.fixable for violation in violations)
    return [found, f"[*] {can_fix} fixable with `ordnung check --fix`."] if fixable and can_fix else [found]


def _as_json(violation: Violation) -> _JsonViolation:
    return {
        "code": violation.code,
        "message": violation.message,
        "filename": violation.path,
        "line": violation.line,
        "column": violation.column + 1,
    }


def _row(placement: Placement, name: str, widths: tuple[int, int]) -> str:
    """A member in a line: its line, its group and its name in columns, and what holds it."""
    group_width, name_width = widths

    line, group = str(placement.line).rjust(6), _group_name(placement.member).ljust(group_width)
    columns = f"{line}  {group}  {name.ljust(name_width)}"
    held = "" if placement.hold is None else _hold_message(placement.hold)
    return f"{columns}  {held}".rstrip()


def _body_name(owner: Owner | None, order_name: str | None) -> str:
    if owner is None:
        return "module"

    named = "" if order_name is None else f" (order {order_name})"
    return f"class {owner.name}{named}"


def _names(placements: Sequence[Placement], source: bytes) -> list[str]:
    """Each member by its name; a barrier, or a block with no name, by its line of the source."""
    lines = decode_source(source).splitlines()
    return [
        placement.member.name
        if isinstance(placement.member, GroupedMember) and placement.member.name
        else line_at(lines, placement.line).strip()
        for placement in placements
    ]


def _group_name(member: GroupedMember | Barrier) -> str:
    return member.group if isinstance(member, GroupedMember) else member.value


def _hold_message(hold: Hold) -> str:
    match hold.after:
        case Barrier.CODE:
            return f"kept after the barrier at line {hold.line}"
        case Barrier.SECTION:
            return f"kept below the section comment above line {hold.line}"
        case member:
            reason = hold.reason.value
            if hold.through is not None:
                through = describe(hold.through)
                reason = f"{reason}, through {through}"
            return f"kept after {member.group} `{member.name}` at line {hold.line}: {reason}"


def _count(files: int) -> str:
    noun = "file" if files == 1 else "files"
    return f"{files} {noun}"
