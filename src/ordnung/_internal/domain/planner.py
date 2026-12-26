"""Choose a layout, protect model semantics and plan one body."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ordnung._internal.domain.order import RankedMember
from ordnung._internal.domain.plan import Plan
from ordnung._internal.domain.rules import safety_rules
from ordnung._internal.domain.sorting import topological_sort
from ordnung._internal.ir.member import Member

if TYPE_CHECKING:
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import ClassOrderSelector, Order
    from ordnung._internal.domain.rules import Constraint
    from ordnung._internal.ir.body import Body


@dataclass(frozen=True, slots=True, kw_only=True)
class Analysis:
    """A classified body, its preferred order and the constraints that take precedence."""

    body: Body
    order: Order
    order_name: str | None
    constraints: tuple[Constraint, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Planner:
    """Decides a body's order: the module order, or the first class order that matches."""

    module_order: Order
    class_orders: ClassOrderSelector
    # a member whose decorator may register it
    registers: Condition
    # a class whose base registers its subclasses in order
    registering_bases: Condition

    def analyze(self, body: Body) -> Analysis:
        """Resolve the layout and apply safety rules to the same classified declarations."""
        rules = safety_rules(body.kind, registers=self.registers, registering_bases=self.registering_bases)
        order = self.module_order
        order_name = None

        if body.owner is not None:
            layout, model = self.class_orders.select(body.owner.member)
            body = model.apply(body, body.owner, layout.plain_assignments)
            rules += model.constraints
            order = layout.order
            order_name = layout.name

        return Analysis(
            body=body,
            order=order,
            order_name=order_name,
            constraints=tuple(constraint for rule in rules for constraint in rule(body)),
        )

    def plan(self, body: Body) -> Plan:
        """Rank declarations by preference and find a permutation that respects all constraints."""
        analysis = self.analyze(body)
        ranks = tuple(
            RankedMember(part.content, analysis.order.rank(part.content))
            if isinstance(part.content, Member)
            else part.content
            for part in analysis.body.parts
        )

        return Plan(
            body=analysis.body,
            ranks=ranks,
            constraints=analysis.constraints,
            order_name=analysis.order_name,
            permutation=tuple(topological_sort(ranks, analysis.constraints, analysis.body.reads)),
        )
