"""Shared class layout and the optional semantics of a built-in order."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.schema import ClassOrderConfig, MatchConfig

if TYPE_CHECKING:
    from ordnung._internal.domain.roles import ClassSemantics

METHODS = ("classmethod", "staticmethod", "abstract-method", "property", "method", "dunder-method", "*")
ATTRIBUTES = ("docstring", "dunder-variable", "constant", "class-variable", "attribute")
_CONSTRUCTION = ("name:__new__", "name:__init__", "name:__post_init__")
DATA_METHODS = (*METHODS[:-1], "private-method", "mangled-method", "*")
DATA_ORDER = (*ATTRIBUTES, "nested-class", *_CONSTRUCTION, *DATA_METHODS)


class BuiltinClassOrder(ClassOrderConfig, frozen=True, kw_only=True):
    """The shipped order. A rule can reuse it with a different match."""

    match: MatchConfig
    alternatives: tuple[MatchConfig, ...] = ()
    semantics: ClassSemantics | None = None
    recognize_model: bool = True
