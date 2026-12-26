"""Lifecycle methods of unittest and Django test cases."""

from __future__ import annotations

from ordnung._internal.integrations.base import METHOD, TEST_ORDER, Integration
from ordnung._internal.layout import GroupConfig, MatchConfig

UNITTEST = Integration(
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
        "class-setup": GroupConfig(kind=METHOD, name=("setUpClass", "setUpTestData")),
        "class-teardown": GroupConfig(kind=METHOD, name=("tearDownClass",)),
        "setup": GroupConfig(kind=METHOD, name=("setUp", "asyncSetUp")),
        "teardown": GroupConfig(kind=METHOD, name=("tearDown", "asyncTearDown")),
    },
    order=("docstring", "class-variable", "attribute", *TEST_ORDER),
)
