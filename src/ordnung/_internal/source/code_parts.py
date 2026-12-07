"""A body of Python cut into the parts that move whole, and put back together."""

from __future__ import annotations

import collections
import dataclasses
import enum
import re
from typing import TYPE_CHECKING

import libcst

from ordnung._internal.domain.member import Statement
from ordnung._internal.source.members import bound_names, statement_of

if TYPE_CHECKING:
    from collections.abc import Sequence

_PRAGMA = re.compile(r"#\s*ordnung:\s*(?P<word>[a-z-]+)\s*$")
# `# noqa`, alone or with codes, as flake8 and ruff read it; the codes of ordnung start with `ORD`
_NOQA = re.compile(r"#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:[,\s]+[A-Z]+[0-9]+)*))?", re.IGNORECASE)


class SectionComments(enum.StrEnum):
    """What a comment does that a blank line parts from the member below it."""

    BARRIER = "barrier"
    ATTACH = "attach"


@dataclasses.dataclass(frozen=True, slots=True)
class CodePart:
    """Statements that move together, with the comments above the first of them."""

    statements: tuple[libcst.BaseStatement, ...]  # as parsed, so the metadata of libcst finds them
    is_barrier: bool  # a barrier: it stays where it is, and nothing passes it
    headed: int = 0  # how many leading lines of the first statement head a section, which keeps them in place


@dataclasses.dataclass(frozen=True, slots=True)
class CodeSection:
    """The comments that head a part of a body: they stay where they are, and nothing passes them."""

    lines: tuple[libcst.EmptyLine, ...]


def cut(  # noqa: WPS210, WPS231  # one pass over the body: pragmas, sections, groups, then names
    body: Sequence[libcst.BaseStatement],
    section_comments: SectionComments,
) -> list[CodePart | CodeSection]:
    """Cut a body into parts and sections; `join` of them gives the body back as it was."""
    parts: list[CodePart | CodeSection] = []
    switched_off = False
    for statement in body:
        lines = tuple(_leading_lines(statement))
        pragmas = {match["word"] for line in lines if line.comment and (match := _PRAGMA.match(line.comment.value))}
        switched = switched_off or bool(pragmas & {"off", "on"})
        switched_off = (switched_off or "off" in pragmas) and "on" not in pragmas

        heading = _heading(lines) if section_comments is SectionComments.BARRIER else ()
        if heading:
            parts.append(CodeSection(heading))

        previous = parts[-1] if parts else None
        if isinstance(previous, CodePart) and _goes_with(statement, previous.statements[-1]):
            parts[-1] = dataclasses.replace(
                previous,
                statements=(*previous.statements, statement),
                is_barrier=previous.is_barrier or switched,
            )
        else:
            is_barrier = switched or not _is_movable(statement, first=not parts) or _has_noqa(statement)
            parts.append(CodePart((statement,), is_barrier=is_barrier, headed=len(heading)))

    # a name defined twice keeps both where they are: which one wins depends on their order
    counts = collections.Counter(name for part in parts if isinstance(part, CodePart) for name in _bound_names(part))
    return [
        dataclasses.replace(part, is_barrier=True)
        if isinstance(part, CodePart) and any(counts[name] > 1 for name in _bound_names(part))
        else part
        for part in parts
    ]


def join(  # noqa: WPS210, WPS231 - the places, their blank lines and the parts that take them
    parts: Sequence[CodePart | CodeSection],
    arrangement: Sequence[int],
) -> list[libcst.BaseStatement]:
    """Put parts and sections back into a body, in their `arrangement`: indices of `parts`.

    The lines of a section go above the statement that follows it. The blank lines above a part stay at its place in
    the body and its comments go with it; a definition next to a new neighbour gets the blank lines the definitions of
    the body have. A part below the part that was above it in the source, or first as it was, keeps its lines.
    """
    code_parts = [part for part in parts if isinstance(part, CodePart)]
    above = {id(code_part): code_parts[index - 1] if index else None for index, code_part in enumerate(code_parts)}
    # the blank lines above a definition of the body; with none to go by, the widest gap of the body
    gaps = [(_is_definition(code_part.statements[0]), _gap(code_part)) for code_part in code_parts[1:]]
    definition_gap = max((gap for is_definition, gap in gaps if is_definition), key=len, default=None)
    if definition_gap is None:
        definition_gap = max((gap for _, gap in gaps), key=len, default=())

    body: list[libcst.BaseStatement] = []
    heading: tuple[libcst.EmptyLine, ...] = ()
    placed: list[CodePart] = []
    for position in arrangement:
        part = parts[position]
        match part:
            case CodeSection(lines=lines):
                heading += lines
            case CodePart(statements=(first, *rest), headed=headed):
                place = len(placed)
                own = tuple(_leading_lines(first)[headed:])
                gap = _gap(code_parts[place])
                previous = placed[-1] if placed else None
                kept = above[id(part)] is previous
                if kept:
                    gap = _gap(part)
                elif previous and not heading and (_is_definition(first) or _is_definition(previous.statements[-1])):
                    gap = max(gap, definition_gap, key=len)

                if heading or headed or not kept:
                    first = _with_leading_lines(first, (*heading, *gap, *own[len(_gap(part)) :]))
                heading = ()
                placed.append(part)
                body += [first, *rest]
            case CodePart():  # pragma: no cover  # a part always holds a statement
                raise AssertionError(part)

    return body


def _gap(code_part: CodePart) -> tuple[libcst.EmptyLine, ...]:
    """The blank lines above a part, up to its first comment: they belong to its place, not to it."""
    own = tuple(_leading_lines(code_part.statements[0])[code_part.headed :])
    comment = next((index for index, line in enumerate(own) if line.comment is not None), len(own))
    return own[:comment]


def _is_definition(statement: libcst.BaseStatement) -> bool:
    return isinstance(statement, libcst.FunctionDef | libcst.ClassDef)


def _leading_lines(statement: libcst.BaseStatement) -> Sequence[libcst.EmptyLine]:
    match statement:
        case libcst.SimpleStatementLine() | libcst.BaseCompoundStatement():
            return statement.leading_lines
        case _:  # pragma: no cover  # libcst has no other statement
            raise AssertionError(statement)


def _with_leading_lines(
    statement: libcst.BaseStatement,
    lines: Sequence[libcst.EmptyLine],
) -> libcst.BaseStatement:
    return statement.with_changes(leading_lines=tuple(lines))


def _heading(lines: tuple[libcst.EmptyLine, ...]) -> tuple[libcst.EmptyLine, ...]:
    """The lines up to the last blank line below a comment: a comment the member below does not touch."""
    end = 0
    seen_comment = False
    for index, line in enumerate(lines):
        seen_comment = seen_comment or line.comment is not None
        if seen_comment and line.comment is None:
            end = index + 1

    return lines[:end]


def _has_noqa(statement: libcst.BaseStatement) -> bool:
    """Whether the line of a member holds a `# noqa` for ordnung: alone, or with a code of ordnung among its codes.

    A `# noqa` with the codes of other linters alone leaves the member to ordnung.
    """
    for comment in _comments_on_the_line_of(statement):
        found = _NOQA.search(comment)
        codes = None if found is None or found["codes"] is None else re.split(r"[,\s]+", found["codes"])
        if found is not None and (codes is None or any(code.upper().startswith("ORD") for code in codes)):
            return True
    return False


def _comments_on_the_line_of(statement: libcst.BaseStatement) -> list[str]:
    """The comments at the end of the lines that name a member: its decorators, and its `def`, `class` or assignment."""
    match statement:
        case libcst.SimpleStatementLine(trailing_whitespace=libcst.TrailingWhitespace(comment=comment)):
            return [] if comment is None else [comment.value]
        case libcst.FunctionDef(decorators=decorators, body=body) | libcst.ClassDef(decorators=decorators, body=body):
            ends = [decorator.trailing_whitespace.comment for decorator in decorators]
            match body:
                case libcst.IndentedBlock(header=header):
                    ends.append(header.comment)
                case libcst.SimpleStatementSuite(trailing_whitespace=trailing):
                    ends.append(trailing.comment)
                case _:  # pragma: no cover  # libcst has no other suite
                    pass
            return [comment.value for comment in ends if comment is not None]
        case _:
            return []


def _is_movable(statement: libcst.BaseStatement, *, first: bool) -> bool:
    """Whether a statement may change its place: a definition, not code that runs for its effect."""
    match statement_of(statement):
        case Statement.OTHER:
            return False
        case Statement.DOCSTRING:
            return first  # a string elsewhere reads as a comment of its place
        case _:
            return True


def _goes_with(statement: libcst.BaseStatement, previous: libcst.BaseStatement) -> bool:
    """Whether a statement moves with the one above it: an overload, a setter, the docstring of an attribute."""
    match statement, previous:
        case libcst.FunctionDef(name=name, decorators=decorators), libcst.FunctionDef(name=previous_name):
            same = name.value == previous_name.value
            return same and (
                _has_overload(previous) or any(_decorates_name(decorator, name.value) for decorator in decorators)
            )
        case libcst.SimpleStatementLine(leading_lines=[]), libcst.SimpleStatementLine(body=[assignment]):
            docstring = statement_of(statement) is Statement.DOCSTRING
            return docstring and isinstance(assignment, libcst.Assign | libcst.AnnAssign | libcst.TypeAlias)
        case _:
            return False


def _bound_names(code_part: CodePart) -> set[str]:
    return {name for statement in code_part.statements for name in bound_names(statement)}


def _has_overload(function: libcst.FunctionDef) -> bool:
    # shortcut: by the written name, `overload` or `<module>.overload`; the full names through the imports come later
    for decorator in function.decorators:
        match decorator.decorator:
            case libcst.Name(value="overload") | libcst.Attribute(attr=libcst.Name(value="overload")):
                return True
            case _:
                pass

    return False


def _decorates_name(decorator: libcst.Decorator, name: str) -> bool:
    """`@name.setter` and the like: a decorator that is an attribute of the function defined above."""
    match decorator.decorator:
        case libcst.Attribute(value=libcst.Name(value=owner)):
            return owner == name
        case _:
            return False
