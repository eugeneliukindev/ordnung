"""The core: one file in, the same file with its members in order out."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.core.results import Reordered
from ordnung._internal.domain.conditions import DecoratedOutside
from ordnung._internal.domain.planner import Planner
from ordnung._internal.source.file import SourceFile

if TYPE_CHECKING:
    from ordnung._internal.core.settings import Settings


def reorder(source: bytes, settings: Settings) -> Reordered:
    """Put the members of a module and of each of its classes in the order of the settings.

    Raises `SourceError` for a source libcst cannot read, and `UnexpectedChangeError` when a bug of ordnung changed more
    than the order of the members.
    """
    registers = DecoratedOutside(*settings.safe_decorators)
    source_file = SourceFile.read(
        source,
        section_comments=settings.section_comments,
        target_version=settings.target_version,
        registers=registers.fits,
    )

    planner = Planner(module_order=settings.module_order, class_orders=settings.class_orders, registers=registers)
    plans = [planner.plan(body) for body in source_file.bodies]

    return Reordered.from_plans(source_file.write([plan.arrangement for plan in plans]), plans)
