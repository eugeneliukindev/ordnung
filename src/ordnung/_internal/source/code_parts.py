"""A body of Python cut into the parts that move whole, and put back together, line by line."""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Statement
from ordnung._internal.source.comments import Pragma, is_noqa, parse_pragma
from ordnung._internal.source.members import bound_names, statement_of

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from ordnung._internal.source.members import Written


class SectionComments(StrEnum):
    """What a comment does that a blank line parts from the member below it."""

    BARRIER = "barrier"
    ATTACH = "attach"


@dataclass(frozen=True, slots=True)
class Line:
    """A line between statements: blank, or a comment alone."""

    # as written, with its end
    text: bytes
    # `None` for a blank line
    comment: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Stretch:
    """Statements as written: the lines above them, their own lines, and the comments on the lines that name them."""

    written: Written
    # the blank and comment lines between the statements above and these
    leading: tuple[Line, ...]
    # their first line, the first decorator of a definition; from 1
    first: int
    # their last line, with the comments that end a block of theirs
    last: int
    # at the end of a decorator, of the `def` or `class`, or of a simple statement
    naming_comments: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class CodePart:
    """Statements that move together, with the lines above the first of them."""

    stretches: tuple[Stretch, ...]
    is_barrier: bool
    # how many leading lines of the first stretch head a section, which keeps them in place
    headed: int = 0

    @property
    def bound_names(self) -> set[str]:
        """The names the statements of the part bind by a definition or an assignment."""
        return {name for stretch in self.stretches for name in bound_names(stretch.written)}

    @property
    def first_statement(self) -> ast.stmt:
        """The statement the part starts with, which names it."""
        return self.stretches[0].written[0]


@dataclass(frozen=True, slots=True)
class CodeSection:
    """The comments that head a part of a body: they stay where they are, and nothing passes them."""

    lines: tuple[Line, ...]


def cut(stretches: Sequence[Stretch], *, section_comments: SectionComments) -> list[CodePart | CodeSection]:
    """Cut a body into parts and sections; `join` of them gives the body back as it was."""
    parts: list[CodePart | CodeSection] = []
    for stretch, switched_off in zip(stretches, _switched_off(stretches), strict=True):
        heading = _heading(stretch.leading, section_comments=section_comments)
        if heading:
            parts.append(CodeSection(heading))

        previous = parts[-1] if parts else None
        if isinstance(previous, CodePart) and _goes_with(stretch, previous.stretches[-1]):
            parts[-1] = CodePart((*previous.stretches, stretch), previous.is_barrier or switched_off, previous.headed)
        else:
            parts.append(
                CodePart((stretch,), _stays(stretch, switched_off=switched_off, first=not parts), len(heading))
            )

    return _names_defined_twice_kept(parts)


def join(  # noqa: WPS210, WPS231 - the places, their blank lines and the parts that take them
    parts: Sequence[CodePart | CodeSection],
    arrangement: Sequence[int],
    *,
    groups: Sequence[int | None],
    code_of: Callable[[Stretch], list[bytes]],
) -> list[bytes]:
    """The lines of a body with its parts and sections in their `arrangement`: indices of `parts`.

    `code_of` gives the lines of a stretch, the bodies inside it written in their arrangements. The lines of a section
    go above the statements that follow it. The blank lines above a part stay at its place in the body and its comments
    go with it; a definition next to a new neighbour gets the blank lines the definitions of the body have, and a part
    next to a new neighbour of another of `groups`, any key for each part and `None` for one of no group, a blank line
    at least. A part below the part that was above it in the source, or first as it was, keeps its lines.
    """
    code_parts = [part for part in parts if isinstance(part, CodePart)]
    above = {id(part): code_parts[index - 1] if index else None for index, part in enumerate(code_parts)}
    # the blank lines above a definition of the body; with none to go by, the widest gap of the body
    gaps = [(_is_definition(part), _gap(part)) for part in code_parts[1:]]
    definition_gap = max((gap for is_definition, gap in gaps if is_definition), key=len, default=None)
    if definition_gap is None:
        definition_gap = max((gap for _, gap in gaps), key=len, default=())
    # none in a body with no blank line
    blank_line = next(((line,) for _, gap in gaps for line in gap), ())

    written: list[bytes] = []
    heading: tuple[Line, ...] = ()
    placed: list[CodePart] = []
    placed_at: list[int] = []
    for position in arrangement:
        part = parts[position]
        if isinstance(part, CodeSection):
            heading += part.lines
            continue

        first, *rest = part.stretches
        own = first.leading[part.headed :]
        previous = placed[-1] if placed else None
        gap = _gap(code_parts[len(placed)])
        if above[id(part)] is previous:
            gap = _gap(part)
        elif previous and not heading and (_is_definition(part) or _is_definition(previous, last=True)):
            gap = max(gap, definition_gap, key=len)
        elif previous and not heading and _of_two_groups(groups[position], groups[placed_at[-1]]):
            gap = max(gap, blank_line, key=len)

        kept = above[id(part)] is previous and not heading
        leading = first.leading if kept else (*heading, *gap, *own[len(_gap(part)) :])
        written += [line.text for line in leading]
        written += code_of(first)
        for stretch in rest:
            written += [line.text for line in stretch.leading]
            written += code_of(stretch)

        heading = ()
        placed.append(part)
        placed_at.append(position)
    return written


def _switched_off(stretches: Sequence[Stretch]) -> list[bool]:
    """For each stretch, whether `# ordnung: off` keeps it in place: below an `off`, or under an `off` or an `on`."""
    switched: list[bool] = []
    off = False
    for stretch in stretches:
        pragmas = {parse_pragma(line.comment) for line in stretch.leading if line.comment}
        switched.append(off or bool(pragmas & {Pragma.OFF, Pragma.ON}))
        off = (off or Pragma.OFF in pragmas) and Pragma.ON not in pragmas
    return switched


def _names_defined_twice_kept(parts: list[CodePart | CodeSection]) -> list[CodePart | CodeSection]:
    """The parts with each one that defines a name another defines too kept in place: which wins depends on order."""
    counts = Counter(name for part in parts if isinstance(part, CodePart) for name in part.bound_names)
    return [
        replace(part, is_barrier=True)
        if isinstance(part, CodePart) and any(counts[name] > 1 for name in part.bound_names)
        else part
        for part in parts
    ]


def _gap(part: CodePart) -> tuple[Line, ...]:
    """The blank lines above a part, up to its first comment: they belong to its place, not to it."""
    own = part.stretches[0].leading[part.headed :]
    comment = next((index for index, line in enumerate(own) if line.comment is not None), len(own))
    return own[:comment]


def _of_two_groups(group: int | None, other: int | None) -> bool:
    """Whether two neighbours are of two groups; a part of no group, as a barrier, is of none."""
    return group is not None and other is not None and group != other


def _is_definition(part: CodePart, *, last: bool = False) -> bool:
    written = part.stretches[-1 if last else 0].written
    return len(written) == 1 and isinstance(written[0], ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)


def _heading(lines: tuple[Line, ...], *, section_comments: SectionComments) -> tuple[Line, ...]:
    """The lines up to the last blank line below a comment: a comment the member below does not touch.

    None when a section comment attaches to the member below.
    """
    if section_comments is SectionComments.ATTACH:
        return ()
    end = 0
    seen_comment = False
    for index, line in enumerate(lines):
        seen_comment = seen_comment or line.comment is not None
        if seen_comment and line.comment is None:
            end = index + 1

    return lines[:end]


def _stays(stretch: Stretch, *, switched_off: bool, first: bool) -> bool:
    """Whether statements stay where they are: under `# ordnung: off`, under a noqa of ordnung, or run for an effect."""
    if switched_off or any(map(is_noqa, stretch.naming_comments)):
        return True
    match statement_of(stretch.written):
        case Statement.OTHER:
            return True
        case Statement.DOCSTRING:
            # a string elsewhere reads as a comment of its place
            return not first
        case _:
            return False


def _goes_with(stretch: Stretch, previous: Stretch) -> bool:
    """Whether statements move with those above them: an overload, a setter, the docstring of an attribute."""
    match stretch.written, previous.written:
        case [ast.FunctionDef() | ast.AsyncFunctionDef() as function], [
            ast.FunctionDef() | ast.AsyncFunctionDef() as above
        ]:
            return function.name == above.name and (
                _has_overload(above)
                or any(_decorates_name(decorator, function.name) for decorator in function.decorator_list)
            )
        case [_], [ast.Assign() | ast.AnnAssign() | ast.TypeAlias()] if not stretch.leading:
            return statement_of(stretch.written) is Statement.DOCSTRING
        case _:
            return False


def _has_overload(function: ast.FunctionDef | ast.AsyncFunctionDef) -> bool:
    # shortcut: by the written name, `overload` or `<module>.overload`; the full names through the imports come later
    return any(
        (isinstance(decorator, ast.Name) and decorator.id == "overload")
        or (isinstance(decorator, ast.Attribute) and decorator.attr == "overload")
        for decorator in function.decorator_list
    )


def _decorates_name(decorator: ast.expr, name: str) -> bool:
    """`@name.setter` and the like: a decorator that is an attribute of the function defined above."""
    return isinstance(decorator, ast.Attribute) and isinstance(decorator.value, ast.Name) and decorator.value.id == name
