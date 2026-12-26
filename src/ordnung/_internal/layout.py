"""Declarative filters shared by built-in layouts and user configuration."""

from __future__ import annotations

import msgspec

from ordnung._internal.domain.order import Sort
from ordnung._internal.ir.member import Visibility


class _Filter(msgspec.Struct, frozen=True, forbid_unknown_fields=True, rename="kebab", omit_defaults=True):
    """Match all specified criteria. Patterns within a criterion are alternatives."""


class GroupConfig(_Filter, frozen=True):
    """Members must match every filter. Within one filter, any listed value can match.

    `kind` names built-in groups, each with the groups below it; `name`, `decorator`, `base`, `metaclass`,
    `annotation` and `value` are globs of full names.
    """

    kind: tuple[str, ...] = ()
    name: tuple[str, ...] = ()
    visibility: tuple[Visibility, ...] = ()
    decorator: tuple[str, ...] = ()
    base: tuple[str, ...] = ()
    metaclass: tuple[str, ...] = ()
    annotation: tuple[str, ...] = ()
    value: tuple[str, ...] = ()
    is_async: bool | None = msgspec.field(default=None, name="async")

    # the sort of the settings when not set
    sort: Sort | None = None


class MatchConfig(_Filter, frozen=True):
    """Select classes that satisfy every specified filter.

    `kind` names built-in groups of a module, such as `enum` or `dataclass`.
    """

    kind: tuple[str, ...] = ()
    name: tuple[str, ...] = ()
    base: tuple[str, ...] = ()
    decorator: tuple[str, ...] = ()
    metaclass: tuple[str, ...] = ()
