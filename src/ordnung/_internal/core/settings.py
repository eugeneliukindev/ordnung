"""What the core needs to order a file, made by the config of the file."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordnung._internal.domain.order import ClassOrders, Order
    from ordnung._internal.source.code_parts import SectionComments
    from ordnung._internal.source.names import TargetVersion


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class Settings:
    """How to order a file: the order of its module and the orders of its classes, and what they give way to."""

    module_order: Order
    class_orders: ClassOrders
    section_comments: SectionComments
    safe_decorators: tuple[str, ...]  # globs of the decorators that register nothing
    target_version: TargetVersion
