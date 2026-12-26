"""Django model fields and managers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.domain.semantics import FieldSemantics
from ordnung._internal.integrations.base import Integration
from ordnung._internal.layout import GroupConfig, MatchConfig

if TYPE_CHECKING:
    from ordnung._internal.ir.member import Member


def _is_field(member: Member) -> bool:
    return member.calls and (
        member.value.endswith("Field")
        or member.value in {"django.db.models.ForeignKey", "django.db.models.OneToOneField"}
    )


DJANGO = Integration(
    semantics=FieldSemantics(_is_field),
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
