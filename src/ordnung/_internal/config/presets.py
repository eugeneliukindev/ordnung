"""Starting orders for modules and classes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from ordnung._internal.config.integrations import DATA_ORDER
from ordnung._internal.config.schema import (
    ClassConfig,
    GroupConfig,
    OrderConfig,
    Preset,
)
from ordnung._internal.domain.member import BuiltinOrder

if TYPE_CHECKING:
    from collections.abc import Mapping

_HEAD = ("docstring", "future-import", "dunder-variable", "import")
_MODULE_ORDER = (
    *_HEAD,
    "type-checking",
    "logger",
    "type-parameter",
    "new-type",
    "type-alias",
    "constant",
    "variable",
    "exception",
    "protocol",
    "abstract-class",
    "enum",
    "typed-dict",
    "named-tuple",
    "class",
    "function",
    "private-class",
    "private-function",
    "*",
    "main-block",
)


@dataclass(frozen=True, slots=True, kw_only=True)
class PresetConfig:
    """Default module and class settings for one preset."""

    module: OrderConfig
    class_: ClassConfig


PRESETS: Mapping[Preset, PresetConfig] = {
    Preset.ORDNUNG: PresetConfig(
        module=OrderConfig(order=_MODULE_ORDER),
        class_=ClassConfig(
            order=DATA_ORDER,
            builtin=(
                BuiltinOrder.ENUM,
                BuiltinOrder.UNITTEST,
                BuiltinOrder.PYDANTIC,
                BuiltinOrder.DJANGO,
                BuiltinOrder.DRF,
                BuiltinOrder.ATTRS,
                BuiltinOrder.DATACLASS,
                BuiltinOrder.MSGSPEC,
                BuiltinOrder.SQLMODEL,
            ),
        ),
    ),
    Preset.MINIMAL: PresetConfig(
        module=OrderConfig(order=(*_HEAD, "*")),
        class_=ClassConfig(order=("docstring", "attribute", "initialization", "*")),
    ),
    Preset.CCE: PresetConfig(
        module=OrderConfig(order=_MODULE_ORDER),
        class_=ClassConfig(
            groups={
                "meta": GroupConfig(kind=("nested-class",), name=("Meta",)),
                "relation-field": GroupConfig(
                    value=("*ForeignKey", "*ManyToManyField", "*OneToOneField", "*GenericRelation"),
                ),
            },
            order=(
                "docstring",
                "meta",
                "nested-class",
                "constant",
                "class-variable",
                "attribute",
                "field",
                "relation-field",
                "name:__new__",
                "name:__init__",
                "name:__post_init__",
                "name:__str__",
                "name:save",
                "name:delete",
                "property",
                "private-property",
                "staticmethod",
                "private-staticmethod",
                "classmethod",
                "private-classmethod",
                "method",
                "private-method",
                "dunder-method",
                "*",
            ),
        ),
    ),
}
