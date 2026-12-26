"""Class orders and the match used only for automatic selection."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.schema import ClassOrderConfig, GroupConfig, MatchConfig
from ordnung._internal.domain.groups import ATTRS_DECORATORS, DATACLASS_DECORATORS
from ordnung._internal.domain.member import BuiltinOrder

if TYPE_CHECKING:
    from collections.abc import Mapping


_METHODS = ("classmethod", "staticmethod", "abstract-method", "property", "method", "dunder-method", "*")
_ATTRIBUTES = ("docstring", "dunder-variable", "constant", "class-variable", "attribute")
_CONSTRUCTION = ("name:__new__", "name:__init__", "name:__post_init__")
_DATA_METHODS = (*_METHODS[:-1], "private-method", "mangled-method", "*")
DATA_ORDER = (*_ATTRIBUTES, "nested-class", *_CONSTRUCTION, *_DATA_METHODS)
_TEST_ORDER = ("class-setup", "class-teardown", "setup", "teardown", "test", "*")
_PYDANTIC_GROUPS = {
    "validator": GroupConfig(
        decorator=(
            "pydantic.field_validator",
            "pydantic.model_validator",
            "pydantic.validator",
            "pydantic.root_validator",
        )
    ),
    "serializer": GroupConfig(decorator=("pydantic.field_serializer", "pydantic.model_serializer")),
    "computed-field": GroupConfig(decorator=("pydantic.computed_field",)),
}
_MODEL_FIELDS = ("docstring", "name:model_config", "constant", "class-variable", "field")
_MODEL_METHODS = (
    "private-attribute",
    "name:model_post_init",
    "validator",
    "serializer",
    "computed-field",
    *_METHODS,
)


class BuiltinClassOrder(ClassOrderConfig, frozen=True, kw_only=True):
    """The shipped order. A rule can reuse it with a different match."""

    match: MatchConfig
    alternatives: tuple[MatchConfig, ...] = ()


BUILTIN_ORDERS: Mapping[str, BuiltinClassOrder] = {
    BuiltinOrder.ENUM: BuiltinClassOrder(
        match=MatchConfig(kind=("enum",)),
        order=("docstring", "sunder-variable", "enum-member", "*"),
    ),
    BuiltinOrder.UNITTEST: BuiltinClassOrder(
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
            "class-setup": GroupConfig(kind=("method",), name=("setUpClass", "setUpTestData", "addClassCleanup")),
            "class-teardown": GroupConfig(kind=("method",), name=("tearDownClass",)),
            "setup": GroupConfig(kind=("method",), name=("setUp", "asyncSetUp")),
            "teardown": GroupConfig(kind=("method",), name=("tearDown", "asyncTearDown")),
        },
        order=("docstring", "class-variable", "attribute", *_TEST_ORDER),
    ),
    BuiltinOrder.PYTEST: BuiltinClassOrder(
        match=MatchConfig(name=("Test*",)),
        groups={
            "class-setup": GroupConfig(kind=("method",), name=("setup_class",)),
            "class-teardown": GroupConfig(kind=("method",), name=("teardown_class",)),
            "setup": GroupConfig(kind=("method",), name=("setup_method",)),
            "teardown": GroupConfig(kind=("method",), name=("teardown_method",)),
        },
        order=("docstring", "attribute", "fixture", *_TEST_ORDER),
    ),
    BuiltinOrder.PYDANTIC: BuiltinClassOrder(
        match=MatchConfig(
            base=(
                "pydantic.BaseModel",
                "pydantic.main.BaseModel",
                "pydantic.RootModel",
                "pydantic.root_model.RootModel",
                "pydantic_settings.BaseSettings",
                "pydantic_settings.main.BaseSettings",
            )
        ),
        groups=_PYDANTIC_GROUPS,
        order=(*_MODEL_FIELDS, *_MODEL_METHODS),
    ),
    BuiltinOrder.DJANGO: BuiltinClassOrder(
        match=MatchConfig(base=("django.db.models.Model", "django.db.models.base.Model")),
        groups={"manager": GroupConfig(value=("*Manager", "*.as_manager", "*.from_queryset"))},
        order=(
            "docstring",
            "field",
            "manager",
            "attribute",
            "nested-class",
            "dunder-method",
            "name:save",
            "name:get_absolute_url",
            "*",
        ),
    ),
    BuiltinOrder.DRF: BuiltinClassOrder(
        match=MatchConfig(
            base=(
                "rest_framework.serializers.Serializer",
                "rest_framework.serializers.ModelSerializer",
                "rest_framework.serializers.HyperlinkedModelSerializer",
                "rest_framework.serializers.ListSerializer",
            )
        ),
        groups={"validator": GroupConfig(kind=("method",), name=("validate_*", "validate"))},
        order=(
            "docstring",
            "field",
            "attribute",
            "nested-class",
            "validator",
            "name:create",
            "name:update",
            "name:to_representation",
            "*",
        ),
    ),
    BuiltinOrder.ATTRS: BuiltinClassOrder(
        match=MatchConfig(decorator=ATTRS_DECORATORS),
        groups={
            "validator": GroupConfig(decorator=("*.validator",)),
            "default": GroupConfig(decorator=("*.default",)),
        },
        order=(
            *_ATTRIBUTES,
            "field",
            "nested-class",
            "name:__attrs_pre_init__",
            "name:__attrs_post_init__",
            "validator",
            "default",
            *_DATA_METHODS,
        ),
    ),
    BuiltinOrder.DATACLASS: BuiltinClassOrder(
        match=MatchConfig(decorator=DATACLASS_DECORATORS),
        order=None,
    ),
    BuiltinOrder.MSGSPEC: BuiltinClassOrder(
        match=MatchConfig(base=("msgspec.Struct", "msgspec.structs.Struct")),
        order=None,
    ),
    BuiltinOrder.SQLMODEL: BuiltinClassOrder(
        match=MatchConfig(base=("sqlmodel.SQLModel", "sqlmodel.main.SQLModel")),
        groups={
            **_PYDANTIC_GROUPS,
            "relationship": GroupConfig(value=("sqlmodel.Relationship", "sqlmodel.main.Relationship")),
        },
        order=(*_MODEL_FIELDS, "relationship", *_MODEL_METHODS),
    ),
    BuiltinOrder.SQLALCHEMY: BuiltinClassOrder(
        alternatives=(MatchConfig(decorator=("*.mapped", "*.mapped_as_dataclass")),),
        match=MatchConfig(
            base=(
                "sqlalchemy.orm.DeclarativeBase",
                "sqlalchemy.orm.DeclarativeBaseNoMeta",
                "sqlalchemy.orm.MappedAsDataclass",
                "Base",
                "*.Base",
            ),
        ),
        groups={
            "column": GroupConfig(kind=("field",)),
            "relationship": GroupConfig(
                value=("sqlalchemy.orm.relationship", "sqlalchemy.ext.associationproxy.association_proxy")
            ),
            "declared-attribute": GroupConfig(
                decorator=("sqlalchemy.orm.declared_attr", "sqlalchemy.orm.declared_attr.*")
            ),
            "validator": GroupConfig(decorator=("sqlalchemy.orm.validates",)),
            "hybrid": GroupConfig(
                decorator=(
                    "sqlalchemy.ext.hybrid.hybrid_property",
                    "sqlalchemy.ext.hybrid.hybrid_method",
                    "*.inplace.*",
                )
            ),
        },
        order=(
            "docstring",
            "dunder-variable",
            "constant",
            "column",
            "relationship",
            "class-variable",
            "attribute",
            "nested-class",
            "declared-attribute",
            "validator",
            "hybrid",
            *_METHODS,
        ),
    ),
}
