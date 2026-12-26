"""Pydantic model fields, validators and serializers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.domain.semantics import FieldSemantics
from ordnung._internal.integrations.base import METHODS, Integration
from ordnung._internal.ir.member import Statement
from ordnung._internal.layout import GroupConfig, MatchConfig

if TYPE_CHECKING:
    from ordnung._internal.ir.member import Member

MODEL_FIELDS = ("docstring", "name:model_config", "constant", "class-variable", "field")
MODEL_METHODS = (
    "private-attribute",
    "name:model_post_init",
    "validator",
    "serializer",
    "computed-field",
    *METHODS,
)


def _is_field(member: Member) -> bool:
    return (
        member.statement is Statement.ANNOTATION and not member.name.startswith("_") and member.name != "model_config"
    )


PYDANTIC = Integration(
    semantics=FieldSemantics(_is_field),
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
    order=(*MODEL_FIELDS, *MODEL_METHODS),
)
