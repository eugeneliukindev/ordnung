"""The presets and the built-in orders of classes ordnung ships, as tables of the config."""

from __future__ import annotations

import dataclasses
import functools
from typing import assert_never

from ordnung._internal.config.schema import (
    BuiltinOrder,
    ClassOrderTable,
    ClassTable,
    GroupTable,
    MatchTable,
    ModuleTable,
    PlainAssignments,
    Preset,
)

_INIT = GroupTable(name=("__init_subclass__", "__new__", "__init__", "__post_init__", "__call__", "__await__"))
_HEAD = ("docstring", "future-import", "dunder-variable", "import")
_MODULE_ORDER = (
    *_HEAD,
    "logger",
    "type-var",
    "type-alias",
    "constant",
    "variable",
    "protocol",
    "abstract-class",
    "exception",
    "enum",
    "typed-dict",
    "named-tuple",
    "class",
    "private-class",
    "function",
    "private-function",
    "*",
    "main-block",
)


# one group of each name for pytest and unittest alike: either order may bring them
_SETUP = GroupTable(
    kind=("method",), name=("setup*", "teardown*", "setUp*", "tearDown*", "asyncSetUp", "asyncTearDown")
)
# the methods of a class after what sets it apart, as the preset `ordnung` orders them
_METHODS = ("classmethod", "abstract-method", "property", "method", "dunder-method", "staticmethod", "*")


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class PresetTables:
    """The orders a preset brings, of a module and of a class, with the groups they name."""

    module: ModuleTable
    class_: ClassTable


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class BuiltinOrderTables:
    """A built-in order of classes, and the groups it names."""

    groups: dict[str, GroupTable]
    order: ClassOrderTable


@functools.cache  # the same tables for every file of a run
def preset_of(preset: Preset) -> PresetTables:
    """The groups and the orders of a preset."""
    match preset:
        case Preset.ORDNUNG:
            return PresetTables(
                module=ModuleTable(group_order=_MODULE_ORDER),
                class_=ClassTable(
                    group_order=(
                        "docstring",
                        "dunder-variable",
                        "constant",
                        "class-variable",
                        "field",
                        "nested-class",
                        # one by one, in the order Python calls them
                        "name:__init_subclass__",
                        "name:__new__",
                        "name:__init__",
                        "name:__post_init__",
                        "name:__call__",
                        "name:__await__",
                        "classmethod",
                        "abstract-method",
                        "property",
                        "method",
                        "dunder-method",
                        "staticmethod",
                        "*",
                        "private",
                        "mangled",
                    ),
                ),
            )

        case Preset.PEP8:
            return PresetTables(
                module=ModuleTable(group_order=(*_HEAD, "*")),
                class_=ClassTable(groups={"init": _INIT}, group_order=("docstring", "field", "init", "*")),
            )

        case Preset.CCE:
            return PresetTables(
                module=ModuleTable(group_order=_MODULE_ORDER),
                class_=ClassTable(
                    groups={
                        "meta": GroupTable(kind=("nested-class",), name=("Meta",)),
                        "outer-fields": GroupTable(
                            value=("*ForeignKey", "*ManyToManyField", "*OneToOneField", "*GenericRelation"),
                        ),
                    },
                    group_order=(
                        "docstring",
                        "meta",
                        "nested-class",
                        "constant",
                        "class-variable",
                        "field",
                        "outer-fields",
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
            )

        case _:  # pragma: no cover  # a case for each member above
            assert_never(preset)


@functools.cache  # the same tables for every file of a run
def builtin_order_of(name: BuiltinOrder) -> BuiltinOrderTables:  # noqa: WPS212 - a return for each order
    """A built-in order of classes and the groups it brings."""
    match name:
        case BuiltinOrder.DJANGO:
            return BuiltinOrderTables(
                groups={"managers": GroupTable(value=("django.db.models.Manager", "*Manager"))},
                order=ClassOrderTable(
                    match=MatchTable(base=("django.db.models.Model",)),
                    group_order=(
                        "docstring",
                        "field",
                        "managers",
                        "nested-class",
                        "dunder-method",
                        "name:save",
                        "name:get_absolute_url",
                        "*",
                    ),
                    plain_assignments=PlainAssignments.FIELD,
                ),
            )

        case BuiltinOrder.PYTEST:
            return BuiltinOrderTables(
                groups={"setup": _SETUP},
                order=ClassOrderTable(
                    match=MatchTable(name=("Test*",)),
                    group_order=("docstring", "fixture", "setup", "test", "*"),
                ),
            )

        case BuiltinOrder.ENUM:
            return BuiltinOrderTables(
                groups={},
                order=ClassOrderTable(
                    match=MatchTable(kind=("enum",)),
                    group_order=("docstring", "sunder-variable", "field", "*"),
                ),
            )

        case BuiltinOrder.PYDANTIC:
            return BuiltinOrderTables(
                groups={
                    "validators": GroupTable(
                        decorator=(
                            "pydantic.field_validator",
                            "pydantic.model_validator",
                            "pydantic.field_serializer",
                            "pydantic.model_serializer",
                            "pydantic.validator",
                            "pydantic.root_validator",
                        ),
                    ),
                },
                order=ClassOrderTable(
                    match=MatchTable(
                        base=("pydantic.BaseModel", "pydantic.main.BaseModel", "pydantic_settings.BaseSettings")
                    ),
                    group_order=(
                        "docstring",
                        "name:model_config",
                        "constant",
                        "class-variable",
                        "field",
                        "validators",
                        *_METHODS,
                    ),
                ),
            )

        case BuiltinOrder.SQLALCHEMY:
            return BuiltinOrderTables(
                groups={
                    "hybrids": GroupTable(
                        decorator=("sqlalchemy.ext.hybrid.hybrid_property", "sqlalchemy.ext.hybrid.hybrid_method"),
                    ),
                },
                order=ClassOrderTable(
                    # a model takes the `Base` of its project, from another module, which is told by its name alone
                    match=MatchTable(
                        base=(
                            "sqlalchemy.orm.DeclarativeBase",
                            "sqlalchemy.orm.DeclarativeBaseNoMeta",
                            "Base",
                            "*.Base",
                        )
                    ),
                    group_order=(
                        "docstring",
                        "dunder-variable",
                        "constant",
                        "field",
                        "nested-class",
                        "hybrids",
                        *_METHODS,
                    ),
                    plain_assignments=PlainAssignments.FIELD,  # `id = Column(Integer)`: a column all the same
                ),
            )

        case BuiltinOrder.UNITTEST:
            return BuiltinOrderTables(
                groups={
                    "class-setup": GroupTable(
                        kind=("method",),
                        name=("setUpClass", "tearDownClass", "setUpTestData", "addClassCleanup"),
                    ),
                    "setup": _SETUP,
                },
                order=ClassOrderTable(
                    match=MatchTable(
                        base=(
                            "unittest.TestCase",
                            "unittest.IsolatedAsyncioTestCase",
                            "django.test.TestCase",
                            "django.test.SimpleTestCase",
                            "django.test.TransactionTestCase",
                        ),
                    ),
                    group_order=("docstring", "class-variable", "field", "class-setup", "setup", "test", "*"),
                ),
            )

        case _:  # pragma: no cover  # a case for each member above
            assert_never(name)
