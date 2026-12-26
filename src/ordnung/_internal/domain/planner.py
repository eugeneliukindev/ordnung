"""Choose a layout, protect model semantics and plan one body."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Member
from ordnung._internal.domain.order import RankedMember
from ordnung._internal.domain.plan import Plan
from ordnung._internal.domain.rules import safety_rules
from ordnung._internal.domain.sorting import topological_sort

if TYPE_CHECKING:
    from ordnung._internal.domain.body import Body
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import ClassOrderSelector, Order


@dataclass(frozen=True, slots=True, kw_only=True)
class Planner:
    """Decides a body's order: the module order, or the first class order that matches."""

    module_order: Order
    class_orders: ClassOrderSelector
    # a member whose decorator may register it
    registers: Condition
    # a class whose base registers its subclasses in order
    registering_bases: Condition

    def plan(self, body: Body) -> Plan:
        """The plan of a body, its classes and the members that depend on each other at import kept apart."""
        rules = safety_rules(body.kind, registers=self.registers, registering_bases=self.registering_bases)
        order = self.module_order
        order_name = None

        if body.owner is not None:
            layout, model = self.class_orders.select(body.owner.member)
            body = model.apply(body, body.owner, layout.plain_assignments)
            rules += model.constraints
            order = layout.order
            order_name = layout.name

        ranks = tuple(
            RankedMember(part.content, order.rank(part.content)) if isinstance(part.content, Member) else part.content
            for part in body.parts
        )
        constraints = tuple(constraint for rule in rules for constraint in rule(body))

        return Plan(
            body=body,
            ranks=ranks,
            constraints=constraints,
            order_name=order_name,
            permutation=tuple(topological_sort(ranks, constraints, body.reads)),
        )
