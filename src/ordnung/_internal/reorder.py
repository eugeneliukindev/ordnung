"""One file reordered: the source in, the same source with its members in order out."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Self

from ordnung._internal.domain.planner import Planner
from ordnung._internal.source.comments import Pragma, has_ordnung_code, parse_pragma
from ordnung._internal.source.file import SourceFile

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import ClassOrderSelector, Order
    from ordnung._internal.domain.planner import Move, Placement, Plan
    from ordnung._internal.source.file import TargetVersion
    from ordnung._internal.source.parts import SectionComments


class CommentIssueKind(Enum):
    """What is wrong with a comment meant for ordnung."""

    UNKNOWN_PRAGMA = "unknown-pragma"
    NOQA_KEEPS_NOTHING = "noqa-keeps-nothing"


@dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    """How to order a file: its module order, its class orders, and what they give way to."""

    module_order: Order
    class_orders: ClassOrderSelector
    section_comments: SectionComments
    # a member whose decorator may register it
    registers: Condition
    # a class whose base registers its subclasses in order
    registering_bases: Condition
    target_version: TargetVersion


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentIssue:
    """An unknown directive or redundant suppression at its original source location."""

    kind: CommentIssueKind
    line: int
    # from 0, in bytes
    column: int
    text: str


@dataclass(frozen=True, slots=True)
class ReorderResult:
    """Reordered bytes, member placements and diagnostics for one source file."""

    output: bytes
    moves: tuple[Move, ...]
    # body by body, each in the order of the source, the module first
    placements: tuple[Placement, ...] = ()
    # in the order of the source
    comment_issues: tuple[CommentIssue, ...] = ()

    @classmethod
    def from_plans(cls, output: bytes, plans: Sequence[Plan], *, comment_issues: Sequence[CommentIssue]) -> Self:
        """The file in order, with the moves and the placements of the plans of its bodies."""
        placements = sorted(
            (placement for plan in plans for placement in plan.placements),
            key=lambda placement: (0 if placement.owner is None else placement.owner.line, placement.line),
        )

        moves = tuple(move for plan in plans for move in plan.moves)
        return cls(output, moves, tuple(placements), tuple(comment_issues))

    @property
    def has_issues(self) -> bool:
        """Whether a check must report a move or a comment issue."""
        return bool(self.moves or self.comment_issues)


def reorder(source: bytes, settings: Settings) -> ReorderResult:
    """Put the members of a module and of each of its classes in the order of the settings.

    Raises `SourceError` for a source `ast` cannot read, and `UnexpectedChangeError` when a bug of ordnung changed more
    than the order of the members.
    """
    source_file, plans = _plan_source(source, settings)
    output = source_file.write(plans)

    issues = [*_unknown_pragmas(source_file), *_noqas_keeping_nothing(source_file, plans, settings)]
    return ReorderResult.from_plans(output, plans, comment_issues=sorted(issues, key=lambda found: found.line))


def _plan_source(source: bytes, settings: Settings) -> tuple[SourceFile, list[Plan]]:
    """A source read, and the plan of each of its bodies."""
    source_file = SourceFile.read(
        source,
        section_comments=settings.section_comments,
        target_version=settings.target_version,
        registers=settings.registers,
    )

    planner = Planner(
        module_order=settings.module_order,
        class_orders=settings.class_orders,
        registers=settings.registers,
        registering_bases=settings.registering_bases,
    )
    return source_file, [planner.plan(body) for body in source_file.bodies]


def _unknown_pragmas(source_file: SourceFile) -> Iterator[CommentIssue]:
    """Each `# ordnung: <word>` of a word ordnung does not know, which does nothing."""
    for comment in source_file.comments:
        word = parse_pragma(comment.text)
        if word is not None and word not in Pragma:
            yield CommentIssue(
                kind=CommentIssueKind.UNKNOWN_PRAGMA, line=comment.line, column=comment.column, text=comment.text
            )


def _noqas_keeping_nothing(
    source_file: SourceFile,
    plans: Sequence[Plan],
    settings: Settings,
) -> Iterator[CommentIssue]:
    """Each noqa naming a code of ordnung that keeps nothing: without it, the same members would move."""
    moves = _moves_of(plans)
    for comment in source_file.comments:
        if not has_ordnung_code(comment.text):
            continue

        _, plans_without = _plan_source(source_file.without(comment), settings)
        if _moves_of(plans_without) == moves:
            yield CommentIssue(
                kind=CommentIssueKind.NOQA_KEEPS_NOTHING, line=comment.line, column=comment.column, text=comment.text
            )


def _moves_of(plans: Sequence[Plan]) -> set[tuple[int, int, str]]:
    return {(move.line, move.column, move.member.name) for plan in plans for move in plan.moves}
