"""Classify declarations in their model context, independently of group positions."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Self

from ordnung._internal.domain.member import AttributeKind, BuiltinOrder, PlainAssignments, Statement, Visibility

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member

_CLASS_VARS = frozenset(("typing.ClassVar", "typing_extensions.ClassVar"))
_ATTRS_FIELDS = frozenset(("attr.ib", "attr.attrib", "attr.field", "attrs.field"))
_DATACLASS_MARKERS = frozenset(("dataclasses.KW_ONLY", "dataclasses.InitVar"))
_ANNOTATED_MODELS = frozenset((BuiltinOrder.DATACLASS, BuiltinOrder.ATTRS, BuiltinOrder.MSGSPEC))
_COLUMNS = frozenset(
    (
        "sqlalchemy.Column",
        "sqlalchemy.schema.Column",
        "sqlalchemy.orm.mapped_column",
        "sqlalchemy.orm.column_property",
        "sqlalchemy.orm.composite",
        "sqlalchemy.orm.synonym",
    )
)


@dataclass(frozen=True, slots=True)
class Attributes:
    """Apply one model's declaration rules to the assignments of a class."""

    model: BuiltinOrder | None
    plain: PlainAssignments | None = None
    auto_attribs: bool = True

    @classmethod
    def for_class(cls, owner: Member, *, model: BuiltinOrder | None, plain: PlainAssignments | None) -> Self:
        """Combine model defaults with explicit assignment and decorator options."""
        auto_attribs = owner.auto_attribs
        if auto_attribs is None:
            auto_attribs = not owner.decorators.intersection(("attr.s", "attr.attrs"))

        return cls(model, plain, auto_attribs)

    def classify(self, member: Member) -> Member:
        """Keep the original syntax available to independent safety rules."""
        if member.visibility in {Visibility.DUNDER, Visibility.SUNDER}:
            return member

        if self.model is BuiltinOrder.ENUM and member.has_default and member.value != "enum.nonmember":
            return replace(member, attribute=AttributeKind.ENUM_MEMBER)

        kind = self._annotated(member) if member.statement is Statement.ANNOTATION else self._assignment(member)
        return replace(member, attribute=kind)

    def _annotated(self, member: Member) -> AttributeKind:
        if self.model is BuiltinOrder.DATACLASS:
            return _dataclass_attribute(member)

        if member.annotation.qualified_type in _CLASS_VARS:
            return AttributeKind.CLASS_VARIABLE

        if self.model in {BuiltinOrder.PYDANTIC, BuiltinOrder.SQLMODEL}:
            return (
                AttributeKind.ATTRIBUTE
                if member.name.startswith("_") or member.name == "model_config"
                else AttributeKind.FIELD
            )

        if self.model is BuiltinOrder.ATTRS and not self.auto_attribs:
            return self._assignment(member)

        return AttributeKind.FIELD if self.model in _ANNOTATED_MODELS else self._factory(member)

    def _assignment(self, member: Member) -> AttributeKind:
        if self.plain is not None:
            return AttributeKind(self.plain.value)

        if self.model in _ANNOTATED_MODELS and member.value not in _ATTRS_FIELDS:
            return AttributeKind.CLASS_VARIABLE

        return self._factory(member)

    def _factory(self, member: Member) -> AttributeKind:
        if member.value in _ATTRS_FIELDS:
            return AttributeKind.FIELD

        if self.model is BuiltinOrder.SQLALCHEMY:
            column = member.value in _COLUMNS or (
                member.annotation.name == "sqlalchemy.orm.Mapped" and not member.has_default
            )
            return AttributeKind.FIELD if column else AttributeKind.ATTRIBUTE

        if self.model in {BuiltinOrder.DJANGO, BuiltinOrder.DRF} and _is_model_field(member):
            return AttributeKind.FIELD

        return AttributeKind.ATTRIBUTE


def _is_model_field(member: Member) -> bool:
    return member.calls and (
        member.value.endswith("Field")
        or member.value in {"django.db.models.ForeignKey", "django.db.models.OneToOneField"}
    )


def _dataclass_attribute(member: Member) -> AttributeKind:
    if member.annotation.postponed_string:
        return AttributeKind.FIELD
    if member.annotation.name in _CLASS_VARS:
        return AttributeKind.CLASS_VARIABLE
    if member.annotation.name in _DATACLASS_MARKERS:
        return AttributeKind.ATTRIBUTE
    return AttributeKind.FIELD
