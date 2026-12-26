"""Translate ordering changes and comment issues into CLI and editor diagnostics."""

from __future__ import annotations

import io
import tokenize
from dataclasses import dataclass
from typing import TYPE_CHECKING, assert_never

from ordnung._internal.domain.body import BodyKind
from ordnung._internal.reorder import CommentIssueKind
from ordnung._internal.source.comments import parse_pragma

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.order import GroupedMember
    from ordnung._internal.domain.plan import Move
    from ordnung._internal.reorder import CommentIssue, ReorderResult


@dataclass(frozen=True, slots=True, kw_only=True)
class Rule:
    """A code of a violation, what it means, and why it matters."""

    # the body whose members it finds out of order, or the issue of a comment it finds
    finds: BodyKind | CommentIssueKind
    code: str
    summary: str
    # paragraphs parted by a blank line, each one line, wrapped as it is printed
    explanation: str


RULES = (
    Rule(
        finds=BodyKind.MODULE,
        code="ORD001",
        summary="a member of a module out of order",
        explanation=(
            "A member of a module stands where the module order of the config does not put it.\n\n"
            "`ordnung check --fix` or `ordnung format` moves it, unless a member it depends on at import, a barrier or a "
            "chain such as the order of registrations keeps it: then it is no violation."
        ),
    ),
    Rule(
        finds=BodyKind.CLASS,
        code="ORD002",
        summary="a member of a class out of order",
        explanation=(
            "A member of a class stands where the class order of the config, or the order of some classes that "
            "matches it, does not put it.\n\n"
            "`ordnung check --fix` or `ordnung format` moves it, unless a member it depends on as the class is made, a "
            "barrier or a chain such as the order of fields keeps it: then it is no violation."
        ),
    ),
    Rule(
        finds=CommentIssueKind.UNKNOWN_PRAGMA,
        code="ORD003",
        summary="a comment of ordnung with a word it does not know",
        explanation=(
            "`# ordnung:` takes `off`, `on` and `skip-file`; with another word, as a misspelt one, the comment does "
            "nothing.\n\n"
            "`# ordnung: skip` on a class is gone since 0.3.0: put `# ordnung: off` as the first line of the body of "
            "the class, which keeps all of its members."
        ),
    ),
    Rule(
        finds=CommentIssueKind.NOQA_KEEPS_NOTHING,
        code="ORD004",
        summary="a noqa of ordnung that keeps nothing in place",
        explanation=(
            "A `# noqa` that names a code of ordnung keeps a member in place, and the members around it on their "
            "side of it. Removing this one leaves the final order unchanged.\n\n"
            "Take the code of ordnung out of the noqa, or the noqa out of the line. A `# noqa` with no code is left "
            "alone: it may be meant for another linter."
        ),
    ),
)


@dataclass(frozen=True, slots=True, kw_only=True)
class Violation:
    """A member out of order in a file, or a comment meant for ordnung that does not do what it says."""

    path: str
    line: int
    # from 0, in bytes
    column: int
    code: str
    message: str
    # the line of the source it is on
    text: str
    # whether `ordnung check --fix` puts it right
    fixable: bool


def rule_for(found: BodyKind | CommentIssueKind) -> Rule:
    """The rule that finds the members of a body out of order, or a comment issue."""
    return next(rule for rule in RULES if rule.finds is found)


def find_violations(path: str, source: bytes, reordered: ReorderResult) -> list[Violation]:
    """Report moves and comment issues at their original source locations."""
    lines = decode_source(source).splitlines()
    moved = [
        Violation(
            path=path,
            line=move.line,
            column=move.column,
            code=rule_for(move.body_kind).code,
            message=_move_message(move),
            text=line_at(lines, move.line),
            fixable=True,
        )
        for move in reordered.moves
    ]
    comments = [
        Violation(
            path=path,
            line=issue.line,
            column=issue.column,
            code=rule_for(issue.kind).code,
            message=_issue_message(issue),
            text=line_at(lines, issue.line),
            fixable=False,
        )
        for issue in reordered.comment_issues
    ]
    return [*moved, *comments]


def describe(member: GroupedMember) -> str:
    """A member as a message names it: a block with no name, such as `if TYPE_CHECKING:`, by its group alone."""
    return f"{member.group} `{member.name}`" if member.name else f"the {member.group} block"


def line_at(lines: Sequence[str], number: int) -> str:
    """A line of a source as text, from 1; empty past its end."""
    return lines[number - 1] if number <= len(lines) else ""


def decode_source(source: bytes) -> str:
    """A source as text, decoded by the encoding it declares."""
    encoding, _ = tokenize.detect_encoding(io.BytesIO(source).readline)
    return source.decode(encoding)


def _move_message(move: Move) -> str:
    """What is wrong with a member out of order, in a line."""
    member = describe(move.member)
    if move.after is None:
        return f"{member} must come first"
    return f"{member} must come after {describe(move.after)}"


def _issue_message(issue: CommentIssue) -> str:
    """What is wrong with a comment meant for ordnung, in a line."""
    match issue.kind:
        case CommentIssueKind.UNKNOWN_PRAGMA if parse_pragma(issue.text) == "skip":
            return "`# ordnung: skip` is gone: put `# ordnung: off` as the first line of the class"
        case CommentIssueKind.UNKNOWN_PRAGMA:
            return f"`{issue.text}` does nothing: ordnung knows `off`, `on` and `skip-file`"
        case CommentIssueKind.NOQA_KEEPS_NOTHING:
            return f"`{issue.text}` keeps nothing in place"
        case _:  # pragma: no cover  # a case for each issue above
            assert_never(issue.kind)
