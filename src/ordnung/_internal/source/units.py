"""A body of Python cut into the units that move whole, and put back together."""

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


class SectionComments(enum.StrEnum):
    """What a comment does that a blank line parts from the member below it."""

    BARRIER = "barrier"
    ATTACH = "attach"


@dataclasses.dataclass(frozen=True, slots=True)
class Unit:
    """Statements that move together, with the comments above the first of them."""

    statements: tuple[libcst.BaseStatement, ...]  # as parsed, so the metadata of libcst finds them
    pinned: bool  # a barrier: it stays where it is, and nothing passes it
    headed: int = 0  # how many leading lines of the first statement head a section, which keeps them in place


@dataclasses.dataclass(frozen=True, slots=True)
class Section:
    """The comments that head a part of a body: they stay where they are, and nothing passes them."""

    lines: tuple[libcst.EmptyLine, ...]


def cut(  # noqa: WPS210, WPS231  # one pass over the body: pragmas, sections, groups, then names
    body: Sequence[libcst.BaseStatement],
    section_comments: SectionComments,
) -> list[Unit | Section]:
    """Cut a body into units and sections; `join` of them gives the body back as it was."""
    parts: list[Unit | Section] = []
    switched_off = False
    for statement in body:
        lines = tuple(_leading_lines(statement))
        pragmas = {match["word"] for line in lines if line.comment and (match := _PRAGMA.match(line.comment.value))}
        switched = switched_off or bool(pragmas & {"off", "on"})
        switched_off = (switched_off or "off" in pragmas) and "on" not in pragmas

        heading = _heading(lines) if section_comments is SectionComments.BARRIER else ()
        if heading:
            parts.append(Section(heading))

        previous = parts[-1] if parts else None
        if isinstance(previous, Unit) and _goes_with(statement, previous.statements[-1]):
            parts[-1] = dataclasses.replace(
                previous,
                statements=(*previous.statements, statement),
                pinned=previous.pinned or switched,
            )
        else:
            pinned = switched or not _is_movable(statement, first=not parts)
            parts.append(Unit((statement,), pinned=pinned, headed=len(heading)))

    # a name defined twice keeps both where they are: which one wins depends on their order
    counts = collections.Counter(name for part in parts if isinstance(part, Unit) for name in _bound_names(part))
    return [
        dataclasses.replace(part, pinned=True)
        if isinstance(part, Unit) and any(counts[name] > 1 for name in _bound_names(part))
        else part
        for part in parts
    ]


def join(  # noqa: WPS210, WPS231 - the places, their blank lines and the units that take them
    parts: Sequence[Unit | Section],
    order: Sequence[int],
) -> list[libcst.BaseStatement]:
    """Put units and sections back into a body, in `order`: indices of `parts`.

    The lines of a section go above the statement that follows it. The blank lines above a unit stay at its place in
    the body and its comments go with it; a definition next to a new neighbour gets the blank lines the definitions of
    the body have. A unit below the unit that was above it in the source, or first as it was, keeps its lines.
    """
    units = [part for part in parts if isinstance(part, Unit)]
    above = {id(unit): units[index - 1] if index else None for index, unit in enumerate(units)}
    # the blank lines above a definition of the body; with none to go by, the widest gap of the body
    gaps = [(_is_definition(unit.statements[0]), _gap(unit)) for unit in units[1:]]
    definition_gap = max((gap for is_definition, gap in gaps if is_definition), key=len, default=None)
    if definition_gap is None:
        definition_gap = max((gap for _, gap in gaps), key=len, default=())

    body: list[libcst.BaseStatement] = []
    heading: tuple[libcst.EmptyLine, ...] = ()
    placed: list[Unit] = []
    for position in order:
        part = parts[position]
        match part:
            case Section(lines=lines):
                heading += lines
            case Unit(statements=(first, *rest), headed=headed):
                place = len(placed)
                own = tuple(_leading_lines(first)[headed:])
                gap = _gap(units[place])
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
            case Unit():  # pragma: no cover  # a unit always holds a statement
                raise AssertionError(part)

    return body


def _gap(unit: Unit) -> tuple[libcst.EmptyLine, ...]:
    """The blank lines above a unit, up to its first comment: they belong to its place, not to it."""
    own = tuple(_leading_lines(unit.statements[0])[unit.headed :])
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


def _bound_names(unit: Unit) -> set[str]:
    return {name for statement in unit.statements for name in bound_names(statement)}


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
