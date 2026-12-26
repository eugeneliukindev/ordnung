"""Django REST Framework serializer fields and validation."""

from __future__ import annotations

from ordnung._internal.integrations.base import Integration
from ordnung._internal.integrations.django import DJANGO
from ordnung._internal.layout import GroupConfig, MatchConfig

DRF = Integration(
    semantics=DJANGO.semantics,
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
