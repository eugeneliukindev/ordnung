"""The conditions on a member that the groups are made of.

Conditions combine with `&`, `|` and `~`: `Is(Statement.FUNCTION) & Visible(Visibility.PRIVATE)`. A pattern is a glob,
matched against a full name, case and all.
"""

from __future__ import annotations

import fnmatch
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from ordnung._internal.ir.member import Member, MemberRole, Statement, Visibility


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


@dataclass(frozen=True, slots=True)
class _Predicate(Condition):
    test: Callable[[Member], bool]

    @override
    def matches(self, member: Member) -> bool:
        return self.test(member)


def _anything(_member: Member) -> bool:
    return True


# Module-level functions keep compiled filters picklable for worker processes.
ANYTHING = _Predicate(_anything)


def _uppercase(member: Member) -> bool:
    return member.name.strip("_").isupper()


UPPERCASE = _Predicate(_uppercase)


def _passes_module_name(member: Member) -> bool:
    return member.passes_module_name


PASSES_MODULE_NAME = _Predicate(_passes_module_name)


def _calls(member: Member) -> bool:
    return member.calls


CALLS = _Predicate(_calls)


def _is_async(member: Member) -> bool:
    return member.is_async


IS_ASYNC = _Predicate(_is_async)


def _refers_to_member(member: Member) -> bool:
    return member.refers_to_member


REFERS_TO_MEMBER = _Predicate(_refers_to_member)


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


class DecoratedOutside(Condition):
    """A decorator of the member matches none of the patterns."""

    __slots__ = ("_patterns",)

    def __init__(self, *patterns: str) -> None:
        self._patterns = _compiled(patterns)

    @override
    def matches(self, member: Member) -> bool:
        return any(self._patterns.match(decorator) is None for decorator in member.decorators)


@dataclass(frozen=True, slots=True)
class RoleIs(Condition):
    """Match a declaration by its role in the enclosing class."""

    role: MemberRole

    @override
    def matches(self, member: Member) -> bool:
        return member.role is self.role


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


@dataclass(frozen=True, slots=True)
class _AllOf(Condition):
    first: Condition
    second: Condition

    @override
    def matches(self, member: Member) -> bool:
        return self.first.matches(member) and self.second.matches(member)


@dataclass(frozen=True, slots=True)
class _AnyOf(Condition):
    first: Condition
    second: Condition

    @override
    def matches(self, member: Member) -> bool:
        return self.first.matches(member) or self.second.matches(member)


@dataclass(frozen=True, slots=True)
class _Not(Condition):
    condition: Condition

    @override
    def matches(self, member: Member) -> bool:
        return not self.condition.matches(member)


def _compiled(patterns: tuple[str, ...]) -> re.Pattern[str]:
    """The globs as one expression, matched case and all, as `fnmatch.fnmatchcase` matches one; none matches nothing."""
    return re.compile("|".join(map(fnmatch.translate, patterns)) if patterns else "(?!)")
