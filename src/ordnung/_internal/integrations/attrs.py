"""Explicit field factories and auto_attribs in attrs classes."""

from __future__ import annotations

from typing import TYPE_CHECKING, override

from ordnung._internal.domain.groups import ATTRS_DECORATORS
from ordnung._internal.domain.semantics import StructSemantics
from ordnung._internal.integrations.base import ATTRIBUTES, DATA_METHODS, Integration
from ordnung._internal.ir.member import MemberRole, Statement
from ordnung._internal.layout import GroupConfig, MatchConfig

if TYPE_CHECKING:
    from ordnung._internal.ir.body import Owner
    from ordnung._internal.ir.member import Member

_EXPLICIT = frozenset(("attr.s", "attr.attrs"))
_ATTRS_FIELDS = frozenset(("attr.ib", "attr.attrib", "attr.field", "attrs.field"))


def _auto_attribs(owner: Owner) -> bool:
    for decorator, keyword, enabled in owner.decorator_flags:
        if decorator in ATTRS_DECORATORS and keyword == "auto_attribs":
            return enabled
    return _EXPLICIT.isdisjoint(owner.member.decorators)


class AttrsSemantics(StructSemantics):
    """An explicit factory always declares a field, other annotations follow auto_attribs."""

    __slots__ = ()

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        if member.value in _ATTRS_FIELDS:
            return MemberRole.FIELD

        if member.statement is Statement.ANNOTATION and not _auto_attribs(owner):
            return MemberRole.CLASS_VARIABLE
        return super().role_of(owner, member)


ATTRS = Integration(
    semantics=AttrsSemantics(),
    match=MatchConfig(decorator=ATTRS_DECORATORS),
    groups={
        "validator": GroupConfig(decorator=("*.validator",)),
        "default": GroupConfig(decorator=("*.default",)),
    },
    order=(
        *ATTRIBUTES,
        "field",
        "nested-class",
        "name:__attrs_pre_init__",
        "name:__attrs_post_init__",
        "validator",
        "default",
        *DATA_METHODS,
    ),
)
