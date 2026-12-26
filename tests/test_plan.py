from __future__ import annotations

from ordnung._internal.config.compiler import compile_settings
from ordnung._internal.config.resolver import resolve
from ordnung._internal.config.schema import Config
from ordnung._internal.domain.body import Body, Dependency, Part
from ordnung._internal.domain.conditions import Anything
from ordnung._internal.domain.member import Member, Statement
from ordnung._internal.domain.planner import Planner

FUNCTION = Part(content=Member(statement=Statement.FUNCTION, name="run"), line=1, column=0)
CONSTANT = Part(content=Member(statement=Statement.ASSIGNMENT, name="LIMIT"), line=4, column=0)


def test_plan_puts_constant_before_function() -> None:
    body = Body(owner=None, parts=(FUNCTION, CONSTANT), dependencies=frozenset())

    plan = _planner().plan(body)

    assert plan.permutation == (1, 0)


def test_plan_keeps_import_dependency_above_its_dependent() -> None:
    body = Body(owner=None, parts=(FUNCTION, CONSTANT), dependencies=frozenset({Dependency(0, 1)}))

    plan = _planner().plan(body)

    assert (plan.permutation, plan.moves) == ((0, 1), ())


def _planner() -> Planner:
    settings = compile_settings(resolve(Config()))
    return Planner(
        module_order=settings.module_order,
        class_orders=settings.class_orders,
        registers=~Anything(),
        registering_bases=~Anything(),
    )
