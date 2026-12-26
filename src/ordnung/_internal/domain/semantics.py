"""Model-specific meaning of declarations, independent of the selected layout."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar, override

from ordnung._internal.ir.member import Member, MemberRole, Statement, Visibility

if TYPE_CHECKING:
    from collections.abc import Callable

    from ordnung._internal.domain.rules import SafetyRule
    from ordnung._internal.ir.body import Body, Owner


class ClassSemantics(ABC):
    """A model owns its declarations and the order constraints they require."""

    __slots__ = ()

    constraints: ClassVar[tuple[SafetyRule, ...]] = ()
    default_assignment: ClassVar[MemberRole | None] = None

    @abstractmethod
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        """Return the model's decision or defer to ordinary Python declarations."""

    def classify(self, owner: Owner, member: Member, plain: PlainAssignments | None = None) -> Member:
        """Only unresolved declarations use Python and layout defaults."""
        if member.visibility in {Visibility.DUNDER, Visibility.SUNDER}:
            return member

        role = self.role_of(owner, member)
        if role is None and member.annotation.is_class_var:
            role = MemberRole.CLASS_VARIABLE

        if role is None and member.statement is Statement.ASSIGNMENT:
            role = MemberRole(plain.value) if plain else self.default_assignment

        return member if role is None else replace(member, role=role)

    def apply(self, body: Body, owner: Owner, plain: PlainAssignments | None) -> Body:
        """Classify once before ranking and checking constraints."""
        parts = tuple(
            replace(part, content=self.classify(owner, part.content, plain))
            if isinstance(part.content, Member)
            else part
            for part in body.parts
        )
        return replace(body, parts=parts)


class PlainAssignments(StrEnum):
    """How to classify unannotated assignments in a class body."""

    CLASS_VARIABLE = "class-variable"
    FIELD = "field"


@dataclass(frozen=True, slots=True)
class FieldSemantics(ClassSemantics):
    """A model whose fields can be recognized by a single filter."""

    is_field: Callable[[Member], bool] | None = None

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        if self.is_field and self.is_field(member) and not member.annotation.is_class_var:
            return MemberRole.FIELD
        return None


class StructSemantics(ClassSemantics):
    """Annotated fields and ordinary class-level assignments."""

    __slots__ = ()

    default_assignment: ClassVar[MemberRole | None] = MemberRole.CLASS_VARIABLE

    @override
    def role_of(self, owner: Owner, member: Member) -> MemberRole | None:
        if member.statement is Statement.ANNOTATION and not member.annotation.is_class_var:
            return MemberRole.FIELD
        return None
