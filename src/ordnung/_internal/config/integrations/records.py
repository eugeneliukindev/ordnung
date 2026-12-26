"""Fields of dataclasses, attrs classes and msgspec structs."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from ordnung._internal.config.integrations.base import ATTRIBUTES, DATA_METHODS, BuiltinClassOrder
from ordnung._internal.config.schema import GroupConfig, MatchConfig
from ordnung._internal.domain.groups import ATTRS_DECORATORS, DATACLASS_DECORATORS
from ordnung._internal.domain.member import MemberRole, Statement
from ordnung._internal.domain.roles import ClassSemantics

if TYPE_CHECKING:
    from ordnung._internal.domain.body import Owner
    from ordnung._internal.domain.member import Member

_EXPLICIT = frozenset(("attr.s", "attr.attrs"))
_ATTRS_FIELDS = frozenset(("attr.ib", "attr.attrib", "attr.field", "attrs.field"))


class StructSemantics(ClassSemantics):
    """Annotated fields and ordinary class-level assignments."""

    __slots__ = ()

    default_assignment: ClassVar[MemberRole | None] = MemberRole.CLASS_VARIABLE

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        if member.statement is Statement.ANNOTATION and not member.annotation.is_class_var:
            return MemberRole.FIELD
        return None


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


DATACLASS = BuiltinClassOrder(
    semantics=DataclassSemantics(),
    match=MatchConfig(decorator=DATACLASS_DECORATORS),
    order=None,
)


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


ATTRS = BuiltinClassOrder(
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

MSGSPEC = BuiltinClassOrder(
    semantics=StructSemantics(),
    match=MatchConfig(base=("msgspec.Struct", "msgspec.structs.Struct")),
    order=None,
)
