"""The tables of the config as the user writes them: the words of TOML, checked by their types alone."""

from __future__ import annotations

from enum import StrEnum

import msgspec

from ordnung._internal.adapters.formatters import FormatterName
from ordnung._internal.domain.member import Visibility
from ordnung._internal.domain.order import Sort
from ordnung._internal.source.code_parts import SectionComments
from ordnung._internal.source.file import TargetVersion

# in a `group-order`: the entries of the preset it does not list, in their order
PRESET_ORDER = "..."
# `name:save` in a `group-order`: a group of that one name, with no table
NAME_SLOT = "name:"
# in a `group-order`: the members of no group it lists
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


class PlainAssignments(StrEnum):
    """What an assignment with no annotation is in a class: a variable of the class, or a field of its instances."""

    CLASS_VARIABLE = "class-variable"
    FIELD = "field"


class Preset(StrEnum):
    """A whole order of the members of a module and of a class, ready to take."""

    ORDNUNG = "ordnung"
    PEP8 = "pep8"
    CCE = "cce"


class BuiltinOrder(StrEnum):
    """An order of classes ordnung ships, for the classes of one sort."""

    DJANGO = "django"
    PYTEST = "pytest"
    ENUM = "enum"
    PYDANTIC = "pydantic"
    SQLALCHEMY = "sqlalchemy"
    UNITTEST = "unittest"


class _Table(msgspec.Struct, frozen=True, forbid_unknown_fields=True, rename="kebab"):
    """A table of the config: its keys are written in kebab case, and an unknown key is a mistake."""


class GroupTable(_Table, frozen=True, omit_defaults=True):
    """A group of the user: the members that match all of its filters; a filter of a list matches by any of its values.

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


class NestedOrderTable(_Table, frozen=True, omit_defaults=True):
    """The groups below a built-in group, in its entry in a `group-order`: `*` inside stands for the group itself."""

    group: str
    group_order: tuple[str | NestedOrderTable, ...]
    # that of the order around it when not set
    sort: Sort | None = None


class ModuleTable(_Table, frozen=True, omit_defaults=True):
    """The order of the members of a module, and the groups of the user it may list."""

    # `None`: that of the preset
    group_order: tuple[str | NestedOrderTable, ...] | None = None
    groups: dict[str, GroupTable] = msgspec.field(default_factory=dict[str, GroupTable])


class MatchTable(_Table, frozen=True, omit_defaults=True):
    """The classes an order of some classes is for: those that match all of its filters, as the filters of a group read them.

    `kind` names built-in groups of a module, such as `enum` or `dataclass`.
    """

    kind: tuple[str, ...] = ()
    name: tuple[str, ...] = ()
    base: tuple[str, ...] = ()
    decorator: tuple[str, ...] = ()
    metaclass: tuple[str, ...] = ()


class ClassOrderTable(_Table, frozen=True, omit_defaults=True):
    """An order of the members of the classes its `match` matches, in place of `class.group-order`."""

    match: MatchTable
    group_order: tuple[str | NestedOrderTable, ...]
    # how a report names it; `None`: by its place in `class.overrides`
    name: str | None = None
    plain_assignments: PlainAssignments = PlainAssignments.CLASS_VARIABLE


class ClassTable(_Table, frozen=True, omit_defaults=True):
    """The order of the members of a class, the groups of the user it may list, and the orders of some classes."""

    # `None`: that of the preset
    group_order: tuple[str | NestedOrderTable, ...] | None = None
    groups: dict[str, GroupTable] = msgspec.field(default_factory=dict[str, GroupTable])
    builtin: tuple[BuiltinOrder, ...] = ()
    # `class.overrides` of the config; the first whose `match` matches a class wins
    class_orders: tuple[ClassOrderTable, ...] = msgspec.field(default=(), name="overrides")


class SettingsTable(_Table, frozen=True):
    """The settings of a file of the config, as the user writes them; a key left out takes its default.

    The orders and the groups of `module` and of `class` left out take those of the preset.
    """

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

    module: ModuleTable = msgspec.field(default_factory=ModuleTable)
    class_: ClassTable = msgspec.field(default_factory=ClassTable, name=_CLASS)

    # `overrides` of the config; each later one over those before it
    file_overrides: tuple[FileOverrideTable, ...] = msgspec.field(default=(), name="overrides")


class FileOverrideTable(_Table, frozen=True, omit_defaults=True):
    """Settings for the files of some patterns of `.gitignore`, from the directory of the config."""

    files: tuple[str, ...]

    sort: Sort | None = None
    extend_safe_decorators: tuple[str, ...] | None = None
    extend_registering_bases: tuple[str, ...] | None = None
    module: ModuleTable | None = None
    class_: ClassTable | None = msgspec.field(default=None, name=_CLASS)
