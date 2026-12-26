"""Shared class layout and the optional semantics of a built-in order."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

from ordnung._internal.layout import GroupConfig

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ordnung._internal.domain.semantics import ClassSemantics
    from ordnung._internal.layout import MatchConfig

METHOD = ("method",)
TEST_ORDER = ("class-setup", "class-teardown", "setup", "teardown", "test", "*")

METHODS = ("classmethod", "staticmethod", "abstract-method", "property", "method", "dunder-method", "*")
ATTRIBUTES = ("docstring", "dunder-variable", "constant", "class-variable", "attribute")
_CONSTRUCTION = ("name:__new__", "name:__init__", "name:__post_init__")
DATA_METHODS = (*METHODS[:-1], "private-method", "mangled-method", "*")
DATA_ORDER = (*ATTRIBUTES, "nested-class", *_CONSTRUCTION, *DATA_METHODS)


@dataclass(frozen=True, slots=True, kw_only=True)
class Integration:
    """The shipped order. A rule can reuse it with a different match."""

    match: MatchConfig
    order: tuple[str, ...] | None
    groups: Mapping[str, GroupConfig] = field(default_factory=dict[str, GroupConfig])
    alternatives: tuple[MatchConfig, ...] = ()
    semantics: ClassSemantics | None = None
    recognize_model: bool = True

    def __post_init__(self) -> None:
        object.__setattr__(self, "groups", MappingProxyType(dict(self.groups)))  # noqa: WPS483 - support Python 3.12
