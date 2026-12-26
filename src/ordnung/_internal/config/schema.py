"""The tables of the config as the user writes them: the words of TOML, checked by their types alone."""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

import msgspec

from ordnung._internal.adapters.formatters import FormatterName
from ordnung._internal.domain.member import PlainAssignments, Visibility
from ordnung._internal.domain.order import Sort
from ordnung._internal.source.file import TargetVersion
from ordnung._internal.source.parts import SectionComments

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

# in an `order`: the entries of the preset it does not list, in their order
PRESET_ORDER = "..."
# `name:save` in an `order`: a group of that one name, with no table
NAME_SLOT = "name:"
# in an `order`: the members of no group it lists
REST = "*"
# the tools, caches and environments left out by default
EXCLUDE = (
    ".bzr",
    ".direnv",
    ".eggs",
    ".git",
    ".git-rewrite",
    ".hg",
    ".ipynb_checkpoints",
    ".mypy_cache",
    ".nox",
    ".pants.d",
    ".pyenv",
    ".pytest_cache",
    ".pytype",
    ".ruff_cache",
    ".svn",
    ".tox",
    ".venv",
    ".vscode",
    "__pypackages__",
    "_build",
    "buck-out",
    "build",
    "dist",
    "node_modules",
    "site-packages",
    "venv",
)
SAFE_DECORATORS = (
    "abc.abstractmethod",
    "attrs.define",
    "attrs.frozen",
    "classmethod",
    "contextlib.asynccontextmanager",
    "contextlib.contextmanager",
    "dataclasses.dataclass",
    "enum.unique",
    "functools.cache",
    "functools.cached_property",
    "functools.lru_cache",
    "functools.singledispatch",
    "functools.singledispatchmethod",
    "functools.total_ordering",
    "functools.wraps",
    "property",
    "pytest.fixture",
    "pytest.mark.*",
    "staticmethod",
    "typing.final",
    "typing.no_type_check",
    "typing.overload",
    "typing.override",
    "typing.runtime_checkable",
    "warnings.deprecated",
)
REGISTERING_BASES = ("django.db.models.Model", "sqlalchemy.orm.DeclarativeBase")

_CLASS = "class"


class Preset(StrEnum):
    """Select the initial module and class orders."""

    ORDNUNG = "ordnung"
    MINIMAL = "minimal"
    CCE = "cce"


class _Config(msgspec.Struct, frozen=True, forbid_unknown_fields=True, rename="kebab"):
    """Accept kebab-case TOML keys and reject unknown settings."""


class GroupConfig(_Config, frozen=True, omit_defaults=True):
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


class NestedOrderConfig(_Config, frozen=True, omit_defaults=True):
    """The groups below a built-in group, in its entry in an `order`: `*` inside stands for the group itself."""

    group: str
    order: tuple[str | NestedOrderConfig, ...]
    # that of the order around it when not set
    sort: Sort | None = None


class OrderConfig(_Config, frozen=True, omit_defaults=True):
    """An ordered list of entries and the groups it defines."""

    # `None`: that of the preset
    order: tuple[str | NestedOrderConfig, ...] | None = None
    groups: dict[str, GroupConfig] = msgspec.field(default_factory=dict[str, GroupConfig])


class MatchConfig(_Config, frozen=True, omit_defaults=True):
    """Select classes that satisfy every specified filter.

    `kind` names built-in groups of a module, such as `enum` or `dataclass`.
    """

    kind: tuple[str, ...] = ()
    name: tuple[str, ...] = ()
    base: tuple[str, ...] = ()
    decorator: tuple[str, ...] = ()
    metaclass: tuple[str, ...] = ()


class ClassOrderConfig(OrderConfig, frozen=True, omit_defaults=True):
    """A named order with its own local groups and assignment policy."""

    plain_assignments: PlainAssignments | None = None


class ClassRuleConfig(_Config, frozen=True):
    """The first matching rule selects a named order, even when automatic matching is off."""

    match: MatchConfig
    use: str


class ClassConfig(OrderConfig, frozen=True, omit_defaults=True):
    """The general class order, named alternatives and their selection rules."""

    builtin: tuple[str, ...] | None = None
    orders: dict[str, ClassOrderConfig] = msgspec.field(default_factory=dict[str, ClassOrderConfig])
    rules: tuple[ClassRuleConfig, ...] | None = None


class Config(_Config, frozen=True):
    """Project settings before preset expansion and file overrides."""

    preset: Preset = Preset.ORDNUNG

    # patterns of `.gitignore`
    exclude: tuple[str, ...] = EXCLUDE
    extend_exclude: tuple[str, ...] = ()
    respect_gitignore: bool = True

    sort: Sort = Sort.SOURCE
    section_comments: SectionComments = SectionComments.BARRIER
    formatter: FormatterName = FormatterName.NONE
    safe_decorators: tuple[str, ...] = SAFE_DECORATORS
    extend_safe_decorators: tuple[str, ...] = ()
    registering_bases: tuple[str, ...] = REGISTERING_BASES
    extend_registering_bases: tuple[str, ...] = ()
    target_version: TargetVersion = TargetVersion.PY312

    module: OrderConfig = msgspec.field(default_factory=OrderConfig)
    class_: ClassConfig = msgspec.field(default_factory=ClassConfig, name=_CLASS)

    # `overrides` of the config; each later one over those before it
    file_overrides: tuple[FileOverrideConfig, ...] = msgspec.field(default=(), name="overrides")


class FileOverrideConfig(_Config, frozen=True, omit_defaults=True):
    """Override settings for paths matching project-relative gitignore patterns."""

    files: tuple[str, ...]

    sort: Sort | None = None
    extend_safe_decorators: tuple[str, ...] | None = None
    extend_registering_bases: tuple[str, ...] | None = None
    module: OrderConfig | None = None
    class_: ClassConfig | None = msgspec.field(default=None, name=_CLASS)


def entry_name(entry: str | NestedOrderConfig) -> str:
    """Return the group name used to replace an inherited entry."""
    return entry.group if isinstance(entry, NestedOrderConfig) else entry


def names_in(order: Sequence[str | NestedOrderConfig]) -> Iterator[str]:
    """Yield the names of all entries, including nested groups."""
    for entry in order:
        yield entry_name(entry)
        if isinstance(entry, NestedOrderConfig):
            yield from names_in(entry.order)
