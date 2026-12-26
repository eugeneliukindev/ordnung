"""Test fixtures, setup and teardown methods."""

from __future__ import annotations

from ordnung._internal.config.integrations.base import BuiltinClassOrder
from ordnung._internal.config.schema import GroupConfig, MatchConfig

_METHOD = ("method",)
_TEST_ORDER = ("class-setup", "class-teardown", "setup", "teardown", "test", "*")

UNITTEST = BuiltinClassOrder(
    match=MatchConfig(
        base=(
            "unittest.TestCase",
            "unittest.IsolatedAsyncioTestCase",
            "django.test.TestCase",
            "django.test.SimpleTestCase",
            "django.test.TransactionTestCase",
        )
    ),
    groups={
        "class-setup": GroupConfig(kind=_METHOD, name=("setUpClass", "setUpTestData")),
        "class-teardown": GroupConfig(kind=_METHOD, name=("tearDownClass",)),
        "setup": GroupConfig(kind=_METHOD, name=("setUp", "asyncSetUp")),
        "teardown": GroupConfig(kind=_METHOD, name=("tearDown", "asyncTearDown")),
    },
    order=("docstring", "class-variable", "attribute", *_TEST_ORDER),
)

PYTEST = BuiltinClassOrder(
    match=MatchConfig(name=("Test*",)),
    groups={
        "class-setup": GroupConfig(kind=_METHOD, name=("setup_class",)),
        "class-teardown": GroupConfig(kind=_METHOD, name=("teardown_class",)),
        "setup": GroupConfig(kind=_METHOD, name=("setup_method",)),
        "teardown": GroupConfig(kind=_METHOD, name=("teardown_method",)),
    },
    order=("docstring", "attribute", "fixture", *_TEST_ORDER),
)
