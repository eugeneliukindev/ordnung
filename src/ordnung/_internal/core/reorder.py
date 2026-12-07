"""The core: one file in, the same file with its members in order out."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Self

from ordnung._internal.domain.conditions import DecoratedOutside
from ordnung._internal.domain.planner import Planner
from ordnung._internal.source.comments import Pragma, names_code_of_ordnung, parse_pragma
from ordnung._internal.source.file import SourceFile

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from ordnung._internal.domain.order import ClassOrders, Order
    from ordnung._internal.domain.planner import Move, Placement, Plan
    from ordnung._internal.source.code_parts import SectionComments
    from ordnung._internal.source.file import TargetVersion


class Mistake(Enum):
    """What is wrong with a comment meant for ordnung."""

    UNKNOWN_PRAGMA = "unknown-pragma"
    NOQA_KEEPS_NOTHING = "noqa-keeps-nothing"


@dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    """How to order a file: the order of its module and the orders of its classes, and what they give way to."""

    module_order: Order
    class_orders: ClassOrders
    section_comments: SectionComments
    # globs of the decorators that register nothing
    safe_decorators: tuple[str, ...]
    target_version: TargetVersion


@dataclass(frozen=True, slots=True, kw_only=True)
class CommentMistake:
    """A comment meant for ordnung that does not do what it says: where it is, and what is wrong with it."""

    mistake: Mistake
    line: int
    # from 0, in bytes
    column: int
    text: str


@dataclass(frozen=True, slots=True)
class Reordered:
    """The file in order, the members that moved to put it in order, and where each member goes."""

    source: bytes
    moves: tuple[Move, ...]
    # body by body, each in the order of the source, the module first
    placements: tuple[Placement, ...] = ()
    # in the order of the source
    comment_mistakes: tuple[CommentMistake, ...] = ()

    @classmethod
    def from_plans(cls, source: bytes, plans: Sequence[Plan], *, comment_mistakes: Sequence[CommentMistake]) -> Self:
        """The file in order, with the moves and the placements of the plans of its bodies."""
        placements = sorted(
            (placement for plan in plans for placement in plan.placements),
            key=lambda placement: (0 if placement.owner is None else placement.owner.line, placement.line),
        )

        moves = tuple(move for plan in plans for move in plan.moves)
        return cls(source, moves, tuple(placements), tuple(comment_mistakes))


def reorder(source: bytes, settings: Settings) -> Reordered:
    """Put the members of a module and of each of its classes in the order of the settings.

    Raises `SourceError` for a source `ast` cannot read, and `UnexpectedChangeError` when a bug of ordnung changed more
    than the order of the members.
    """
    source_file, plans = _planned(source, settings)
    written = source_file.write([plan.arrangement for plan in plans], groups=[plan.groups for plan in plans])

    mistakes = [*_unknown_pragmas(source_file), *_noqas_keeping_nothing(source_file, plans, settings)]
    return Reordered.from_plans(written, plans, comment_mistakes=sorted(mistakes, key=lambda found: found.line))


def _planned(source: bytes, settings: Settings) -> tuple[SourceFile, list[Plan]]:
    """A source read, and the plan of each of its bodies."""
    registers = DecoratedOutside(*settings.safe_decorators)
    source_file = SourceFile.read(
        source,
        section_comments=settings.section_comments,
        target_version=settings.target_version,
        registers=registers.fits,
    )

    planner = Planner(module_order=settings.module_order, class_orders=settings.class_orders, registers=registers)
    return source_file, [planner.plan(body) for body in source_file.bodies]


def _unknown_pragmas(source_file: SourceFile) -> Iterator[CommentMistake]:
    """Each `# ordnung: <word>` of a word ordnung does not know, which does nothing."""
    for comment in source_file.comments:
        word = parse_pragma(comment.text)
        if word is not None and word not in set(Pragma):
            yield CommentMistake(
                mistake=Mistake.UNKNOWN_PRAGMA, line=comment.line, column=comment.column, text=comment.text
            )


def _noqas_keeping_nothing(
    source_file: SourceFile,
    plans: Sequence[Plan],
    settings: Settings,
) -> Iterator[CommentMistake]:
    """Each noqa naming a code of ordnung that keeps nothing: without it, the same members would move."""
    moves = _moves_of(plans)
    for comment in source_file.comments:
        if not names_code_of_ordnung(comment.text):
            continue

        _, plans_without = _planned(source_file.without(comment), settings)
        if _moves_of(plans_without) == moves:
            yield CommentMistake(
                mistake=Mistake.NOQA_KEEPS_NOTHING, line=comment.line, column=comment.column, text=comment.text
            )


def _moves_of(plans: Sequence[Plan]) -> set[tuple[int, int, str]]:
    return {(move.line, move.column, move.name) for plan in plans for move in plan.moves}
