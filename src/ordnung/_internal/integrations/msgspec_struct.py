"""Annotated fields in msgspec structs."""

from __future__ import annotations

from ordnung._internal.domain.semantics import StructSemantics
from ordnung._internal.integrations.base import Integration
from ordnung._internal.layout import MatchConfig

MSGSPEC = Integration(
    semantics=StructSemantics(),
    match=MatchConfig(base=("msgspec.Struct", "msgspec.structs.Struct")),
    order=None,
)
