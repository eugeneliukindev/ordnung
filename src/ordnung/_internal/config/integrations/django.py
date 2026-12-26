"""Django model and serializer field factories."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.integrations.base import BuiltinClassOrder
from ordnung._internal.config.schema import GroupConfig, MatchConfig
from ordnung._internal.domain.roles import FieldSemantics

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member


def _is_field(member: Member) -> bool:
    return member.calls and (
        member.value.endswith("Field")
        or member.value in {"django.db.models.ForeignKey", "django.db.models.OneToOneField"}
    )


_SEMANTICS = FieldSemantics(_is_field)

DJANGO = BuiltinClassOrder(
    semantics=_SEMANTICS,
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
)

DRF = BuiltinClassOrder(
    semantics=_SEMANTICS,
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
)
