"""Fixture and lifecycle methods of pytest classes."""

from __future__ import annotations

from ordnung._internal.integrations.base import METHOD, TEST_ORDER, Integration
from ordnung._internal.layout import GroupConfig, MatchConfig

PYTEST = Integration(
    match=MatchConfig(name=("Test*",)),
    groups={
        "class-setup": GroupConfig(kind=METHOD, name=("setup_class",)),
        "class-teardown": GroupConfig(kind=METHOD, name=("teardown_class",)),
        "setup": GroupConfig(kind=METHOD, name=("setup_method",)),
        "teardown": GroupConfig(kind=METHOD, name=("teardown_method",)),
    },
    order=("docstring", "attribute", "fixture", *TEST_ORDER),
)
