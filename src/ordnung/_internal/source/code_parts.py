"""A body of Python cut into the parts that move whole, and put back together, line by line."""

from __future__ import annotations

import ast
import collections
import dataclasses
import enum
import re
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Statement
from ordnung._internal.source.members import bound_names, statement_of

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from ordnung._internal.source.members import Written

_PRAGMA = re.compile(r"#\s*ordnung:\s*(?P<word>[a-z-]+)\s*$")
# `# noqa`, alone or with codes, as flake8 and ruff read it; the codes of ordnung start with `ORD`
_NOQA = re.compile(r"#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:[,\s]+[A-Z]+[0-9]+)*))?", re.IGNORECASE)


class SectionComments(enum.StrEnum):
    """What a comment does that a blank line parts from the member below it."""

    BARRIER = "barrier"
    ATTACH = "attach"


@dataclasses.dataclass(frozen=True, slots=True)
class Line:
    """A line between statements: blank, or a comment alone."""

    text: bytes  # as written, with its end
    comment: str | None  # `None` for a blank line


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Stretch:
    """Statements as written: the lines above them, their own lines, and the comments on the lines that name them."""

    written: Written
    leading: tuple[Line, ...]  # the blank and comment lines between the statements above and these
    first: int  # their first line, the first decorator of a definition; from 1
    last: int  # their last line, with the comments that end a block of theirs
    naming_comments: tuple[str, ...]  # at the end of a decorator, of the `def` or `class`, or of a simple statement


@dataclasses.dataclass(frozen=True, slots=True)
class CodePart:
    """Statements that move together, with the lines above the first of them."""

    stretches: tuple[Stretch, ...]
    is_barrier: bool  # it stays where it is, and nothing passes it
    headed: int = 0  # how many leading lines of the first stretch head a section, which keeps them in place

    @property
    def first_statement(self) -> ast.stmt:
        """The statement the part starts with, which names it."""
        return self.stretches[0].written[0]


@dataclasses.dataclass(frozen=True, slots=True)
class CodeSection:
    """The comments that head a part of a body: they stay where they are, and nothing passes them."""

    lines: tuple[Line, ...]


def cut(stretches: Sequence[Stretch], section_comments: SectionComments) -> list[CodePart | CodeSection]:
    """Cut a body into parts and sections; `join` of them gives the body back as it was."""
    parts: list[CodePart | CodeSection] = []
    for stretch, switched_off in zip(stretches, _switched_off(stretches), strict=True):
        heading = _heading_of(stretch, section_comments)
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
    code_of: Callable[[Stretch], list[bytes]],
) -> list[bytes]:
    """The lines of a body with its parts and sections in their `arrangement`: indices of `parts`.

    `code_of` gives the lines of a stretch, the bodies inside it written in their arrangements. The lines of a section
    go above the statements that follow it. The blank lines above a part stay at its place in the body and its comments
    go with it; a definition next to a new neighbour gets the blank lines the definitions of the body have. A part
    below the part that was above it in the source, or first as it was, keeps its lines.
    """
    code_parts = [part for part in parts if isinstance(part, CodePart)]
    above = {id(part): code_parts[index - 1] if index else None for index, part in enumerate(code_parts)}
    # the blank lines above a definition of the body; with none to go by, the widest gap of the body
    gaps = [(_is_definition(part), _gap(part)) for part in code_parts[1:]]
    definition_gap = max((gap for is_definition, gap in gaps if is_definition), key=len, default=None)
    if definition_gap is None:
        definition_gap = max((gap for _, gap in gaps), key=len, default=())

    written: list[bytes] = []
    heading: tuple[Line, ...] = ()
    placed: list[CodePart] = []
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

        kept = above[id(part)] is previous and not heading
        leading = first.leading if kept else (*heading, *gap, *own[len(_gap(part)) :])
        written += [line.text for line in leading]
        written += code_of(first)
        for stretch in rest:
            written += [line.text for line in stretch.leading]
            written += code_of(stretch)

        heading = ()
        placed.append(part)
    return written


def _stays(stretch: Stretch, *, switched_off: bool, first: bool) -> bool:
    """Whether statements stay where they are: under `# ordnung: off` or a `# noqa` of ordnung, or not movable."""
    return switched_off or not _is_movable(stretch.written, first=first) or _has_noqa(stretch)


def _switched_off(stretches: Sequence[Stretch]) -> list[bool]:
    """For each stretch, whether `# ordnung: off` keeps it in place: below an `off`, or under an `off` or an `on`."""
    switched: list[bool] = []
    off = False
    for stretch in stretches:
        pragmas = {found["word"] for line in stretch.leading if line.comment and (found := _PRAGMA.match(line.comment))}
        switched.append(off or bool(pragmas & {"off", "on"}))
        off = (off or "off" in pragmas) and "on" not in pragmas
    return switched


def _names_defined_twice_kept(parts: list[CodePart | CodeSection]) -> list[CodePart | CodeSection]:
    """The parts with each one that defines a name another defines too kept in place: which wins depends on order."""
    counts = collections.Counter(name for part in parts if isinstance(part, CodePart) for name in _bound_names(part))
    return [
        dataclasses.replace(part, is_barrier=True)
        if isinstance(part, CodePart) and any(counts[name] > 1 for name in _bound_names(part))
        else part
        for part in parts
    ]


def _gap(part: CodePart) -> tuple[Line, ...]:
    """The blank lines above a part, up to its first comment: they belong to its place, not to it."""
    own = part.stretches[0].leading[part.headed :]
    comment = next((index for index, line in enumerate(own) if line.comment is not None), len(own))
    return own[:comment]


def _is_definition(part: CodePart, *, last: bool = False) -> bool:
    written = part.stretches[-1 if last else 0].written
    return len(written) == 1 and isinstance(written[0], ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)


def _heading_of(stretch: Stretch, section_comments: SectionComments) -> tuple[Line, ...]:
    """The lines above statements that head a section; none when a section comment attaches to the member below."""
    return _heading(stretch.leading) if section_comments is SectionComments.BARRIER else ()


def _heading(lines: tuple[Line, ...]) -> tuple[Line, ...]:
    """The lines up to the last blank line below a comment: a comment the member below does not touch."""
    end = 0
    seen_comment = False
    for index, line in enumerate(lines):
        seen_comment = seen_comment or line.comment is not None
        if seen_comment and line.comment is None:
            end = index + 1

    return lines[:end]


def _has_noqa(stretch: Stretch) -> bool:
    """Whether the line of a member holds a `# noqa` for ordnung: alone, or with a code of ordnung among its codes.

    A `# noqa` with the codes of other linters alone leaves the member to ordnung.
    """
    for comment in stretch.naming_comments:
        found = _NOQA.search(comment)
        codes = None if found is None or found["codes"] is None else re.split(r"[,\s]+", found["codes"])
        if found is not None and (codes is None or any(code.upper().startswith("ORD") for code in codes)):
            return True
    return False


def _is_movable(written: Written, *, first: bool) -> bool:
    """Whether statements may change their place: a definition, not code that runs for its effect."""
    match statement_of(written):
        case Statement.OTHER:
            return False
        case Statement.DOCSTRING:
            return first  # a string elsewhere reads as a comment of its place
        case _:
            return True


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


def _bound_names(code_part: CodePart) -> set[str]:
    return {name for stretch in code_part.stretches for name in bound_names(stretch.written)}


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
