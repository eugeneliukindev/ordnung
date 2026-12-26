"""Dataclass field declarations and constructor markers."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from ordnung._internal.domain.groups import DATACLASS_DECORATORS
from ordnung._internal.domain.semantics import StructSemantics
from ordnung._internal.integrations.base import Integration
from ordnung._internal.ir.member import MemberRole
from ordnung._internal.layout import MatchConfig

if TYPE_CHECKING:
    from ordnung._internal.ir.body import Owner
    from ordnung._internal.ir.member import Member


class DataclassSemantics(StructSemantics):
    """Dataclasses inspect the outer annotation when building the constructor."""

    __slots__ = ()

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        annotation = member.annotation
        if annotation.postponed_string or annotation.name in {"typing.Annotated", "typing_extensions.Annotated"}:
            return MemberRole.FIELD
        if annotation.name in {"dataclasses.KW_ONLY", "dataclasses.InitVar"}:
            return MemberRole.ATTRIBUTE

        return super().role_of(owner, member)


DATACLASS = Integration(
    semantics=DataclassSemantics(),
    match=MatchConfig(decorator=DATACLASS_DECORATORS),
    order=None,
)
