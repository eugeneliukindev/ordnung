"""A body of Python split into the parts that move whole, and put back together, line by line."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Self

from ordnung._internal.domain.member import Statement
from ordnung._internal.source.comments import Pragma, parse_pragma

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from ordnung._internal.source.statements import Line, Span


class SectionComments(StrEnum):
    """What a comment does that a blank line parts from the member below it."""

    BARRIER = "barrier"
    ATTACH = "attach"


@dataclass(frozen=True, slots=True)
class CodePart:
    """Statements that move together, with the lines above the first of them."""

    spans: tuple[Span, ...]
    fixed: bool
    # how many leading lines of the first span head a section, which keeps them in place
    headed: int = 0

    @property
    def noqa_lines(self) -> tuple[int, ...]:
        """Every suppression protects the whole group, including overloads and setters."""
        return tuple(line for span in self.spans for line in span.noqa_lines)

    @property
    def bound_names(self) -> set[str]:
        """The names the statements of the part bind by a definition or an assignment."""
        return {name for span in self.spans for name in span.binds}


@dataclass(frozen=True, slots=True)
class CodeSection:
    """The comments that head a part of a body: they stay where they are, and nothing passes them."""

    lines: tuple[Line, ...]


def split(spans: Sequence[Span], *, section_comments: SectionComments) -> list[CodePart | CodeSection]:
    """Cut a body into parts and sections; `join` of them gives the body back as it was."""
    parts: list[CodePart | CodeSection] = []
    for span, switched_off in zip(spans, _switched_off(spans), strict=True):
        heading = _heading(span.leading, section_comments=section_comments)
        if heading:
            parts.append(CodeSection(heading))

        previous = parts[-1] if parts else None
        if isinstance(previous, CodePart) and span.goes_with_previous:
            parts[-1] = CodePart((*previous.spans, span), previous.fixed or switched_off, previous.headed)
        else:
            parts.append(CodePart((span,), _stays(span, switched_off=switched_off, first=not parts), len(heading)))

    return _names_defined_twice_kept(parts)


def join(
    parts: Sequence[CodePart | CodeSection],
    permutation: Sequence[int],
    *,
    entry_indices: Sequence[int | None],
    code_of: Callable[[Span], list[bytes]],
) -> list[bytes]:
    """The lines of a body with its parts and sections in their `permutation`: indices of `parts`.

    `code_of` gives the lines of a span, the bodies inside it written in their permutations. The lines of a section
    go above the statements that follow it. `entry_indices` tells for each part where its group stands in the order, `None`
    for a part of no group: two neighbours of two groups get a blank line between them.
    """
    code_parts = [part for part in parts if isinstance(part, CodePart)]
    spacing = _Spacing.from_code_parts(code_parts)

    output: list[bytes] = []
    heading: tuple[Line, ...] = ()
    # the parts in the order of the source: the n-th part written takes the blank lines of the n-th place
    slots = iter(code_parts)
    neighbour: tuple[CodePart, int | None] | None = None
    for position in permutation:
        part = parts[position]
        if isinstance(part, CodeSection):
            heading += part.lines
            continue

        leading = spacing.leading(
            part, next(slots), neighbour=neighbour, entry_index=entry_indices[position], heading=heading
        )
        output += _lines_of(part, leading, code_of)
        heading = ()
        neighbour = (part, entry_indices[position])
    return output


@dataclass(frozen=True, slots=True, kw_only=True)
class _Spacing:
    """The lines above each part of a body put in a new permutation: its blank lines, and the comments above it."""

    # by the `id` of a part, the part above it in the source
    above: dict[int, CodePart | None]
    # the widest gap above a definition of the body; with none to go by, the widest above any part
    definition_gap: tuple[Line, ...]
    # one blank line; none in a body with no blank line
    blank_line: tuple[Line, ...]

    @classmethod
    def from_code_parts(cls, code_parts: Sequence[CodePart]) -> Self:
        """The spacing of a body, by the blank lines above its parts but the first."""
        gaps = [(_is_definition(part), _gap(part)) for part in code_parts[1:]]
        definition_gap = max((gap for is_definition, gap in gaps if is_definition), key=len, default=None)
        if definition_gap is None:
            definition_gap = max((gap for _, gap in gaps), key=len, default=())
        return cls(
            above={id(part): code_parts[index - 1] if index else None for index, part in enumerate(code_parts)},
            definition_gap=definition_gap,
            blank_line=next(((line,) for _, gap in gaps for line in gap), ()),
        )

    def leading(
        self,
        part: CodePart,
        slot: CodePart,
        *,
        neighbour: tuple[CodePart, int | None] | None,
        entry_index: int | None,
        heading: tuple[Line, ...],
    ) -> tuple[Line, ...]:
        """The lines above a part written where `slot` stands in the source, below `neighbour` and its entry.

        A part below the part that was above it in the source, or first as it was, keeps its lines. Another keeps its
        comments. At a new boundary, keep the spacing of definitions around definitions. Consecutive assignments of
        one group share a block. Separate different groups by one blank line if the body uses them. The lines of
        `heading` go first.
        """
        first = part.spans[0]
        comments = first.leading[part.headed + len(_gap(part)) :]
        previous, previous_entry_index = neighbour or (None, None)
        if self.above[id(part)] is previous:
            return (*heading, *_gap(part), *comments) if heading else first.leading

        gap = _gap(slot)
        if previous is not None and not heading:
            gap = self._between(previous, part, entries=(previous_entry_index, entry_index), gap=gap)
        return (*heading, *gap, *comments)

    def _between(
        self,
        previous: CodePart,
        part: CodePart,
        *,
        entries: tuple[int | None, int | None],
        gap: tuple[Line, ...],
    ) -> tuple[Line, ...]:
        """The gap between new neighbours. Barriers and imports keep the spacing of their slot."""
        if _is_definition(part) or _is_definition(previous, last=True):
            return max(gap, self.definition_gap, key=len)
        if None in entries:
            return gap
        if entries[0] != entries[1]:
            return self.blank_line
        if _is_assignment(previous) and _is_assignment(part):
            return ()
        return gap


def _switched_off(spans: Sequence[Span]) -> list[bool]:
    """For each span, whether `# ordnung: off` keeps it in place: below an `off`, or under an `off` or an `on`."""
    switched: list[bool] = []
    off = False
    for span in spans:
        pragmas = {parse_pragma(line.comment) for line in span.leading if line.comment}
        switched.append(off or bool(pragmas & {Pragma.OFF, Pragma.ON}))
        off = (off or Pragma.OFF in pragmas) and Pragma.ON not in pragmas
    return switched


def _names_defined_twice_kept(parts: list[CodePart | CodeSection]) -> list[CodePart | CodeSection]:
    """The parts with each one that defines a name another defines too kept in place: which wins depends on order."""
    counts = Counter(name for part in parts if isinstance(part, CodePart) for name in part.bound_names)
    return [
        replace(part, fixed=True)
        if isinstance(part, CodePart) and any(counts[name] > 1 for name in part.bound_names)
        else part
        for part in parts
    ]


def _lines_of(part: CodePart, leading: tuple[Line, ...], code_of: Callable[[Span], list[bytes]]) -> list[bytes]:
    """The lines of a part: `leading` above its first span, the lines above each other span as they are."""
    leadings = (leading, *(span.leading for span in part.spans[1:]))
    lines: list[bytes] = []
    for span, above in zip(part.spans, leadings, strict=True):
        lines += [line.text for line in above]
        lines += code_of(span)
    return lines


def _gap(part: CodePart) -> tuple[Line, ...]:
    """The blank lines above a part, up to its first comment: they belong to its place, not to it."""
    own = part.spans[0].leading[part.headed :]
    comment = next((index for index, line in enumerate(own) if line.comment is not None), len(own))
    return own[:comment]


def _is_assignment(part: CodePart) -> bool:
    return part.spans[0].member.statement in {Statement.ASSIGNMENT, Statement.ANNOTATION}


def _is_definition(part: CodePart, *, last: bool = False) -> bool:
    span = part.spans[-1] if last else part.spans[0]
    return span.member.statement in {Statement.FUNCTION, Statement.CLASS}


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


def _stays(span: Span, *, switched_off: bool, first: bool) -> bool:
    """Whether statements stay where they are: under `# ordnung: off` or run for an effect."""
    if switched_off:
        return True
    match span.member.statement:
        case Statement.OTHER:
            return True
        case Statement.DOCSTRING:
            # a string elsewhere reads as a comment of its place
            return not first
        case _:
            return False
