"""SQLModel fields and relationships."""

from __future__ import annotations

from ordnung._internal.integrations.base import Integration
from ordnung._internal.integrations.pydantic import MODEL_FIELDS, MODEL_METHODS, PYDANTIC
from ordnung._internal.layout import GroupConfig, MatchConfig

SQLMODEL = Integration(
    semantics=PYDANTIC.semantics,
    match=MatchConfig(base=("sqlmodel.SQLModel", "sqlmodel.main.SQLModel")),
    groups={
        **PYDANTIC.groups,
        "relationship": GroupConfig(value=("sqlmodel.Relationship", "sqlmodel.main.Relationship")),
    },
    order=(*MODEL_FIELDS, "relationship", *MODEL_METHODS),
)
