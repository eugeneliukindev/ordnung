"""Enum values and the hooks that affect their construction."""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, ClassVar, override

from ordnung._internal.config.integrations.base import BuiltinClassOrder
from ordnung._internal.config.schema import MatchConfig
from ordnung._internal.domain.conditions import Is, Named, RoleIs
from ordnung._internal.domain.member import MemberRole, Statement, Visibility
from ordnung._internal.domain.roles import ClassSemantics
from ordnung._internal.domain.rules import Reason, keep_before, keeps_order_among

if TYPE_CHECKING:
    from ordnung._internal.domain.body import Owner
    from ordnung._internal.domain.member import Member
    from ordnung._internal.domain.rules import SafetyRule

# Python 3.12 also turns bare nested classes into enum values.
_ORDERED = RoleIs(MemberRole.ENUM_MEMBER) | Is(Statement.CLASS)
_DESCRIPTORS = frozenset(("enum.nonmember", "property", "classmethod", "staticmethod", "enum.property"))


class EnumSemantics(ClassSemantics):
    """Python constructs enum values before it considers type qualifiers."""

    __slots__ = ()

    constraints: ClassVar[tuple[SafetyRule, ...]] = (
        partial(keeps_order_among, _ORDERED, Reason.ENUM_ORDER),
        partial(
            keep_before,
            Named("_ignore_", "_generate_next_value_"),
            _ORDERED | RoleIs(MemberRole.ENUM_IGNORED),
            Reason.ENUM_HOOKS,
        ),
    )

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        if member.name in owner.ignored_names:
            return MemberRole.ENUM_IGNORED
        if member.visibility is Visibility.MANGLED:
            return None

        if member.decorators[:1] == ("enum.member",):
            return MemberRole.ENUM_MEMBER
        if member.has_default and member.value not in _DESCRIPTORS:
            return MemberRole.ENUM_MEMBER
        return None


ENUM = BuiltinClassOrder(
    semantics=EnumSemantics(),
    match=MatchConfig(kind=("enum",)),
    order=("docstring", "name:_ignore_", "name:_generate_next_value_", "enum-member", "*"),
)
