"""Shared model behavior and layouts for Pydantic and SQLModel."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.integrations.base import METHODS, BuiltinClassOrder
from ordnung._internal.config.schema import GroupConfig, MatchConfig
from ordnung._internal.domain.member import Statement
from ordnung._internal.domain.roles import FieldSemantics

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member


def _is_field(member: Member) -> bool:
    return (
        member.statement is Statement.ANNOTATION and not member.name.startswith("_") and member.name != "model_config"
    )


_SEMANTICS = FieldSemantics(_is_field)
_MODEL_FIELDS = ("docstring", "name:model_config", "constant", "class-variable", "field")
_MODEL_METHODS = (
    "private-attribute",
    "name:model_post_init",
    "validator",
    "serializer",
    "computed-field",
    *METHODS,
)


PYDANTIC = BuiltinClassOrder(
    semantics=_SEMANTICS,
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
    groups={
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
    },
    order=(*_MODEL_FIELDS, *_MODEL_METHODS),
)

SQLMODEL = BuiltinClassOrder(
    semantics=_SEMANTICS,
    match=MatchConfig(base=("sqlmodel.SQLModel", "sqlmodel.main.SQLModel")),
    groups={
        **PYDANTIC.groups,
        "relationship": GroupConfig(value=("sqlmodel.Relationship", "sqlmodel.main.Relationship")),
    },
    order=(*_MODEL_FIELDS, "relationship", *_MODEL_METHODS),
)
