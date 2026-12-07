from __future__ import annotations

from ordnung._internal.config.builder import SettingsBuilder
from ordnung._internal.config.schema import SettingsTable
from ordnung._internal.domain.body import Body, Part
from ordnung._internal.domain.conditions import Anything
from ordnung._internal.domain.member import Member, Statement
from ordnung._internal.domain.planner import Planner

FUNCTION = Part(member=Member(statement=Statement.FUNCTION, name="run"), is_section=False, line=1, column=0)
CONSTANT = Part(member=Member(statement=Statement.ASSIGNMENT, name="LIMIT"), is_section=False, line=4, column=0)


def test_plan_puts_constant_before_function() -> None:
    body = Body(owner=None, parts=(FUNCTION, CONSTANT), needs=frozenset())

    plan = _planner().plan(body)

    assert plan.arrangement == (1, 0)


def test_plan_keeps_member_needed_at_import_above_its_user() -> None:
    body = Body(owner=None, parts=(FUNCTION, CONSTANT), needs=frozenset({(0, 1)}))

    plan = _planner().plan(body)

    assert (plan.arrangement, plan.moves) == ((0, 1), ())


def _planner() -> Planner:
    settings = SettingsBuilder(SettingsTable()).settings()
    return Planner(module_order=settings.module_order, class_orders=settings.class_orders, registers=~Anything())
