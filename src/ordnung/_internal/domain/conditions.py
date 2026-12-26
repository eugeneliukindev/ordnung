"""The conditions on a member that the groups are made of.

Conditions combine with `&`, `|` and `~`: `Is(Statement.FUNCTION) & Visible(Visibility.PRIVATE)`. A pattern is a glob,
matched against a full name, case and all.
"""

from __future__ import annotations

import fnmatch
import re
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from collections.abc import Iterable

    from ordnung._internal.domain.member import AttributeKind, Member, Statement, Visibility


class Condition(ABC):
    """A test of a member."""

    __slots__ = ()

    @abstractmethod
    def matches(self, member: Member) -> bool:
        """Whether the member meets the condition."""

    def __and__(self, other: Condition) -> Condition:
        return _AllOf(self, other)

    def __or__(self, other: Condition) -> Condition:
        return _AnyOf(self, other)

    def __invert__(self) -> Condition:
        return _Not(self)


class Anything(Condition):
    """Every member: the condition of no filter, such as the `match` of an order of all classes."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return True


class Is(Condition):
    """The member is written as one of these statements."""

    __slots__ = ("_statements",)

    def __init__(self, *statements: Statement) -> None:
        self._statements = statements

    @override
    def matches(self, member: Member) -> bool:
        return member.statement in self._statements


class Visible(Condition):
    """The name of the member has one of these visibilities."""

    __slots__ = ("_visibilities",)

    def __init__(self, *visibilities: Visibility) -> None:
        self._visibilities = visibilities

    @override
    def matches(self, member: Member) -> bool:
        return member.visibility in self._visibilities


class UpperCase(Condition):
    """The name is in upper case, as a constant's is, its underscores aside."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return member.name.strip("_").isupper()


class DecoratedOutside(Condition):
    """A decorator of the member matches none of the patterns."""

    __slots__ = ("_patterns",)

    def __init__(self, *patterns: str) -> None:
        self._patterns = _compiled(patterns)

    @override
    def matches(self, member: Member) -> bool:
        return any(self._patterns.match(decorator) is None for decorator in member.decorators)


class PassesModuleName(Condition):
    """What the member is assigned passes `__name__` to a call."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return member.passes_module_name


class Calls(Condition):
    """What the member is assigned calls something as the module is imported."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return member.calls


class IsAsync(Condition):
    """The member is an async function."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return member.is_async


class RefersToMember(Condition):
    """The member is another member of its body under a second name, such as `__radd__ = __add__`."""

    __slots__ = ()

    @override
    def matches(self, member: Member) -> bool:
        return member.refers_to_member


class AttributeIs(Condition):
    """Match the role of an attribute within its class."""

    __slots__ = ("_kind",)

    def __init__(self, kind: AttributeKind) -> None:
        self._kind = kind

    @override
    def matches(self, member: Member) -> bool:
        return member.attribute is self._kind


class _Glob(Condition):
    """A name of the member matches one of the patterns."""

    __slots__ = ("_patterns",)

    def __init__(self, *patterns: str) -> None:
        self._patterns = _compiled(patterns)

    @abstractmethod
    def _matched_names(self, member: Member) -> Iterable[str]:
        """The names of the member the patterns are matched against; an empty name matches none."""

    @override
    def matches(self, member: Member) -> bool:
        return any(self._patterns.match(name) is not None for name in self._matched_names(member))


class Named(_Glob):
    """The name of the member matches one of the patterns."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return (member.name,)


class DecoratedBy(_Glob):
    """A decorator of the member matches one of the patterns."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return member.decorators


class Inherits(_Glob):
    """A direct base class of the member matches one of the patterns."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return member.bases


class Metaclass(_Glob):
    """The metaclass of the member matches one of the patterns."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return (member.metaclass,)


class Annotated(_Glob):
    """The annotation of the member matches one of the patterns."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return (member.annotation.name,)


class Assigned(_Glob):
    """What the member is assigned matches one of the patterns: a call, a subscript or a name."""

    __slots__ = ()

    @override
    def _matched_names(self, member: Member) -> Iterable[str]:
        return (member.value,)


class _AllOf(Condition):
    __slots__ = ("_first", "_second")

    def __init__(self, first: Condition, second: Condition) -> None:
        self._first = first
        self._second = second

    @override
    def matches(self, member: Member) -> bool:
        return self._first.matches(member) and self._second.matches(member)


class _AnyOf(Condition):
    __slots__ = ("_first", "_second")

    def __init__(self, first: Condition, second: Condition) -> None:
        self._first = first
        self._second = second

    @override
    def matches(self, member: Member) -> bool:
        return self._first.matches(member) or self._second.matches(member)


class _Not(Condition):
    __slots__ = ("_condition",)

    def __init__(self, condition: Condition) -> None:
        self._condition = condition

    @override
    def matches(self, member: Member) -> bool:
        return not self._condition.matches(member)


def _compiled(patterns: tuple[str, ...]) -> re.Pattern[str]:
    """The globs as one expression, matched case and all, as `fnmatch.fnmatchcase` matches one; none matches nothing."""
    return re.compile("|".join(map(fnmatch.translate, patterns)) if patterns else "(?!)")
