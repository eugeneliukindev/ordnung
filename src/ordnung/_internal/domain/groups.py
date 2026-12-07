"""The built-in groups: what a member of a module or of a class is.

Each group is one row: its name, its parent and its condition. A condition is tried only when the parent fits, so it
says only what sets the group apart from its parent. A parent comes before its children in a table.

Below most groups stands a variant of it for private names, `private-<group>`, and in a class one for mangled names
below that, `mangled-<group>`.
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, override

from ordnung._internal.domain.body import BodyKind
from ordnung._internal.domain.conditions import (
    Annotated,
    Assigned,
    AssignmentsAreFields,
    Condition,
    DecoratedBy,
    Inherits,
    Is,
    Metaclass,
    Named,
    RefersToMember,
    UpperCase,
    Visible,
)
from ordnung._internal.domain.member import Statement, Visibility

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.domain.member import Member


_FINAL = Annotated("typing*.Final")
_FIXTURE = DecoratedBy("pytest.fixture", "pytest_asyncio.fixture")
_DEPRECATED = DecoratedBy("*.deprecated", "deprecated")  # `warnings`, `typing_extensions` and the like
_PROPERTY = ("property", "functools.cached_property")
_FUNCTIONAL_CLASSES = ("typing*.TypedDict", "typing*.NamedTuple", "collections.namedtuple")
_BINARY_OPERATORS = (
    "add",
    "sub",
    "mul",
    "matmul",
    "truediv",
    "floordiv",
    "mod",
    "divmod",
    "pow",
    "lshift",
    "rshift",
    "and",
    "xor",
    "or",
)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class BuiltinGroup:
    """A built-in group, a node of the tree of groups."""

    name: str
    parent: BuiltinGroup | None
    fits: Condition
    variant_of: BuiltinGroup | None = None  # the group whose members of one kind of name it holds, as `_x` or `_x_`

    @property
    def depth(self) -> int:
        """How far down the tree the group is: a group with no parent is at 0, a variant as deep as its group."""
        if self.variant_of is not None:
            return self.variant_of.depth
        return 0 if self.parent is None else self.parent.depth + 1

    def holds(self, member: Member) -> bool:
        """Whether a member is of the group: it fits the group and each group above it."""
        return (self.parent is None or self.parent.holds(member)) and self.fits.fits(member)


_DOCSTRING = BuiltinGroup(name="docstring", parent=None, fits=Is(Statement.DOCSTRING))
_PRIVATE = Visible(Visibility.PRIVATE, Visibility.MANGLED)

# Of a module.
_IMPORT = BuiltinGroup(name="import", parent=None, fits=Is(Statement.IMPORT, Statement.TYPE_CHECKING_BLOCK))
_FUTURE_IMPORT = BuiltinGroup(name="future-import", parent=_IMPORT, fits=Named("__future__"))
_TYPE_CHECKING = BuiltinGroup(name="type-checking", parent=_IMPORT, fits=Is(Statement.TYPE_CHECKING_BLOCK))

# Variables.
_MODULE_VARIABLE = BuiltinGroup(
    name="variable",
    parent=None,
    fits=Is(Statement.ASSIGNMENT, Statement.ANNOTATION, Statement.TYPE_ALIAS),
)
_DUNDER_VARIABLE = BuiltinGroup(name="dunder-variable", parent=_MODULE_VARIABLE, fits=Visible(Visibility.DUNDER))

_TYPE_ALIAS = BuiltinGroup(
    name="type-alias",
    parent=_MODULE_VARIABLE,
    fits=Is(Statement.TYPE_ALIAS)
    | Annotated("typing*.TypeAlias")
    | Assigned(
        "typing*.TypeAliasType",
        "typing*.Union",
        "typing*.Optional",
        "typing*.Literal",
        "typing*.Callable",
        "collections.abc.Callable",
        "typing*.TypeVar",
        "typing*.ParamSpec",
        "typing*.TypeVarTuple",
        "typing*.NewType",
    ),
)
_TYPE_VAR = BuiltinGroup(
    name="type-var",
    parent=_TYPE_ALIAS,
    fits=Assigned("typing*.TypeVar", "typing*.ParamSpec", "typing*.TypeVarTuple"),
)
_NEW_TYPE = BuiltinGroup(name="new-type", parent=_TYPE_ALIAS, fits=Assigned("typing*.NewType"))

_MODULE_CONSTANT = BuiltinGroup(name="constant", parent=_MODULE_VARIABLE, fits=UpperCase() | _FINAL)
_ALIAS = BuiltinGroup(name="alias", parent=_MODULE_VARIABLE, fits=Is(Statement.ASSIGNMENT) & RefersToMember())
LOGGER = BuiltinGroup(
    name="logger",
    parent=_MODULE_VARIABLE,
    fits=Assigned("logging.getLogger", "structlog.get_logger", "structlog.stdlib.get_logger"),
)
APP = BuiltinGroup(
    name="app",
    parent=_MODULE_VARIABLE,
    fits=Assigned(
        "fastapi*.FastAPI",
        "fastapi*.APIRouter",
        "flask*.Flask",
        "flask*.Blueprint",
        "starlette*.Starlette",
        "litestar*.Litestar",
        "quart*.Quart",
        "sanic*.Sanic",
        "aiohttp.web*.Application",
        "celery*.Celery",
        "typer*.Typer",
    ),
)

# Classes.
_CLASS = BuiltinGroup(name="class", parent=None, fits=Is(Statement.CLASS) | Assigned(*_FUNCTIONAL_CLASSES))
_PROTOCOL = BuiltinGroup(name="protocol", parent=_CLASS, fits=Inherits("typing*.Protocol"))
ENUM = BuiltinGroup(name="enum", parent=_CLASS, fits=Inherits("enum.*Enum", "enum.*Flag"))
_EXCEPTION = BuiltinGroup(name="exception", parent=_CLASS, fits=Inherits("*Error", "*Exception", "*Warning"))

_TYPED_DICT = BuiltinGroup(
    name="typed-dict",
    parent=_CLASS,
    fits=Inherits("typing*.TypedDict") | Assigned("typing*.TypedDict"),
)
_NAMED_TUPLE = BuiltinGroup(
    name="named-tuple",
    parent=_CLASS,
    fits=Inherits("typing*.NamedTuple") | Assigned("typing*.NamedTuple", "collections.namedtuple"),
)
_DATACLASS = BuiltinGroup(
    name="dataclass",
    parent=_CLASS,
    fits=DecoratedBy("dataclasses.dataclass", "attrs.*", "attr.s", "attr.attrs", "pydantic.dataclasses.dataclass"),
)

_ABSTRACT_CLASS = BuiltinGroup(
    name="abstract-class", parent=_CLASS, fits=Inherits("abc.ABC") | Metaclass("abc.ABCMeta")
)
_METACLASS = BuiltinGroup(name="metaclass", parent=_CLASS, fits=Inherits("type", "abc.ABCMeta", "enum.EnumType"))

# Functions.
_FUNCTION = BuiltinGroup(name="function", parent=None, fits=Is(Statement.FUNCTION))
_DUNDER_FUNCTION = BuiltinGroup(name="dunder-function", parent=_FUNCTION, fits=Visible(Visibility.DUNDER))
_FIXTURE_FUNCTION = BuiltinGroup(name="fixture", parent=_FUNCTION, fits=_FIXTURE)
_TEST_FUNCTION = BuiltinGroup(name="test", parent=_FUNCTION, fits=Named("test*"))
_DEPRECATED_FUNCTION = BuiltinGroup(name="deprecated", parent=_FUNCTION, fits=_DEPRECATED)
_ENDPOINT = BuiltinGroup(
    name="endpoint",
    parent=_FUNCTION,
    fits=DecoratedBy(
        *(f"*.{method}" for method in ("get", "post", "put", "patch", "delete", "head", "options", "trace")),
        "*.route",
        "*.api_route",
        "*.websocket",
        "*.command",
        "*.task",
        "celery.shared_task",
        "*.hookimpl",
    ),
)

_MAIN_BLOCK = BuiltinGroup(name="main-block", parent=None, fits=Is(Statement.MAIN))

_MODULE_PRIVATE = tuple(
    BuiltinGroup(name=f"private-{group.name}", parent=group, fits=_PRIVATE, variant_of=group)
    for group in (
        _MODULE_VARIABLE,
        _TYPE_ALIAS,
        _TYPE_VAR,
        _NEW_TYPE,
        _MODULE_CONSTANT,
        _ALIAS,
        LOGGER,
        APP,
        _CLASS,
        _PROTOCOL,
        ENUM,
        _EXCEPTION,
        _TYPED_DICT,
        _NAMED_TUPLE,
        _DATACLASS,
        _ABSTRACT_CLASS,
        _METACLASS,
        _FUNCTION,
        _ENDPOINT,
        _DEPRECATED_FUNCTION,
    )
)

MODULE_GROUPS = (
    _DOCSTRING,
    # Imports.
    _IMPORT,
    _FUTURE_IMPORT,
    _TYPE_CHECKING,
    # Variables.
    _MODULE_VARIABLE,
    _DUNDER_VARIABLE,
    _TYPE_ALIAS,
    _TYPE_VAR,
    _NEW_TYPE,
    _MODULE_CONSTANT,
    _ALIAS,
    LOGGER,
    APP,
    # Classes.
    _CLASS,
    _PROTOCOL,
    ENUM,
    _EXCEPTION,
    _TYPED_DICT,
    _NAMED_TUPLE,
    _DATACLASS,
    _ABSTRACT_CLASS,
    _METACLASS,
    # Functions.
    _FUNCTION,
    _DUNDER_FUNCTION,
    _FIXTURE_FUNCTION,
    _TEST_FUNCTION,
    _ENDPOINT,
    _DEPRECATED_FUNCTION,
    _MAIN_BLOCK,
    *_MODULE_PRIVATE,
)

# Of a class.
_SPECIAL = Visible(Visibility.DUNDER, Visibility.SUNDER)
# a member of a class whose place among the others is part of what the class is
IS_FIELD = (
    (Is(Statement.ANNOTATION) & ~Annotated("typing*.ClassVar")) | (Is(Statement.ASSIGNMENT) & AssignmentsAreFields())
) & ~_SPECIAL
# `title = property(_get)` and `__iter__ = values` are methods written as assignments
_IS_METHOD_ASSIGNED = Is(Statement.ASSIGNMENT) & (Assigned(*_PROPERTY) | RefersToMember())

# Fields and variables.
_FIELD = BuiltinGroup(name="field", parent=None, fits=IS_FIELD)
_CLASS_VARIABLE = BuiltinGroup(
    name="class-variable",
    parent=None,
    fits=Is(Statement.ASSIGNMENT, Statement.ANNOTATION) & ~IS_FIELD & ~_IS_METHOD_ASSIGNED,
)
_CLASS_DUNDER_VARIABLE = BuiltinGroup(name="dunder-variable", parent=_CLASS_VARIABLE, fits=_SPECIAL)
_SUNDER_VARIABLE = BuiltinGroup(
    name="sunder-variable",
    parent=_CLASS_DUNDER_VARIABLE,
    fits=Visible(Visibility.SUNDER),
    variant_of=_CLASS_DUNDER_VARIABLE,
)
_CLASS_CONSTANT = BuiltinGroup(name="constant", parent=_CLASS_VARIABLE, fits=UpperCase() | _FINAL)

_NESTED_CLASS = BuiltinGroup(name="nested-class", parent=None, fits=Is(Statement.CLASS))

# Methods.
_METHOD = BuiltinGroup(
    name="method",
    parent=None,
    fits=Is(Statement.FUNCTION) | _IS_METHOD_ASSIGNED,
)
_DUNDER_METHOD = BuiltinGroup(name="dunder-method", parent=_METHOD, fits=Visible(Visibility.DUNDER))

_DUNDER_GROUPS = tuple(
    BuiltinGroup(name=name, parent=_DUNDER_METHOD, fits=Named(*(f"__{method}__" for method in methods)))
    for name, methods in (
        ("lifecycle", ("new", "init", "post_init", "init_subclass", "class_getitem", "del")),
        ("representation", ("repr", "str", "format", "bytes")),
        ("comparison", ("eq", "ne", "lt", "le", "gt", "ge", "hash")),
        ("conversion", ("bool", "int", "float", "complex", "index", "round", "trunc", "floor", "ceil")),
        (
            "operator",
            (
                *(f"{prefix}{method}" for method in _BINARY_OPERATORS for prefix in ("", "r", "i")),
                *("neg", "pos", "abs", "invert"),
            ),
        ),
        (
            "container",
            ("len", "length_hint", "iter", "reversed", "contains", "getitem", "setitem", "delitem", "missing"),
        ),
        ("context-manager", ("enter", "exit", "aenter", "aexit")),
        ("async-protocol", ("aiter", "anext", "await")),
        ("attribute-access", ("getattr", "getattribute", "setattr", "delattr", "dir")),
        ("descriptor", ("get", "set", "delete", "set_name")),
        (
            "pickling",
            ("getstate", "setstate", "getnewargs", "getnewargs_ex", "reduce", "reduce_ex", "copy", "deepcopy"),
        ),
    )
)

_SUNDER_METHOD = BuiltinGroup(
    name="sunder-method",
    parent=_METHOD,
    fits=Visible(Visibility.SUNDER),
    variant_of=_METHOD,
)
_PROPERTY_KIND = BuiltinGroup(name="property", parent=_METHOD, fits=DecoratedBy(*_PROPERTY) | Assigned(*_PROPERTY))
_CLASSMETHOD = BuiltinGroup(name="classmethod", parent=_METHOD, fits=DecoratedBy("classmethod"))
_STATICMETHOD = BuiltinGroup(name="staticmethod", parent=_METHOD, fits=DecoratedBy("staticmethod"))
_ABSTRACT_METHOD = BuiltinGroup(name="abstract-method", parent=_METHOD, fits=DecoratedBy("abc.abstractmethod"))
_METHOD_ALIAS = BuiltinGroup(name="method-alias", parent=_METHOD, fits=Is(Statement.ASSIGNMENT) & RefersToMember())
_FIXTURE_METHOD = BuiltinGroup(name="fixture", parent=_METHOD, fits=_FIXTURE)
_TEST_METHOD = BuiltinGroup(name="test", parent=_METHOD, fits=Named("test*"))
_OVERRIDE = BuiltinGroup(name="override", parent=_METHOD, fits=DecoratedBy("typing*.override"))
_DEPRECATED_METHOD = BuiltinGroup(name="deprecated", parent=_METHOD, fits=_DEPRECATED)

_CLASS_PRIVATE = tuple(
    (
        group,
        BuiltinGroup(name=f"private-{group.name}", parent=group, fits=_PRIVATE, variant_of=group),
    )
    for group in (
        _FIELD,
        _CLASS_VARIABLE,
        _CLASS_CONSTANT,
        _NESTED_CLASS,
        _METHOD,
        _PROPERTY_KIND,
        _CLASSMETHOD,
        _STATICMETHOD,
        _ABSTRACT_METHOD,
        _METHOD_ALIAS,
        _OVERRIDE,
        _DEPRECATED_METHOD,
    )
)
_CLASS_MANGLED = tuple(
    BuiltinGroup(name=f"mangled-{group.name}", parent=private, fits=Visible(Visibility.MANGLED), variant_of=group)
    for group, private in _CLASS_PRIVATE
)

CLASS_GROUPS = (
    _DOCSTRING,
    # Fields and variables.
    _FIELD,
    _CLASS_VARIABLE,
    _CLASS_DUNDER_VARIABLE,
    _SUNDER_VARIABLE,
    _CLASS_CONSTANT,
    _NESTED_CLASS,
    # Methods.
    _METHOD,
    _DUNDER_METHOD,
    *_DUNDER_GROUPS,
    _SUNDER_METHOD,
    _PROPERTY_KIND,
    _CLASSMETHOD,
    _STATICMETHOD,
    _ABSTRACT_METHOD,
    _METHOD_ALIAS,
    _FIXTURE_METHOD,
    _TEST_METHOD,
    _OVERRIDE,
    _DEPRECATED_METHOD,
    *(private for _, private in _CLASS_PRIVATE),
    *_CLASS_MANGLED,
)


class InGroup(Condition):
    """The member is of one of these built-in groups, or of a group below one of them."""

    __slots__ = ("_groups",)

    def __init__(self, *groups: BuiltinGroup) -> None:
        self._groups = groups

    @override
    def fits(self, member: Member) -> bool:
        return any(group.holds(member) for group in self._groups)


def classify(member: Member, groups: Sequence[BuiltinGroup]) -> frozenset[BuiltinGroup]:
    """The deepest groups a member fits, one on each branch of the tree it fits."""
    fitting: set[BuiltinGroup] = set()
    for group in groups:
        if (group.parent is None or group.parent in fitting) and group.fits.fits(member):
            fitting.add(group)

    return frozenset(fitting - {child.parent for child in fitting})


def builtin_groups(kind: BodyKind) -> Sequence[BuiltinGroup]:
    """The built-in groups of a module or of a class, a parent before its children."""
    return MODULE_GROUPS if kind is BodyKind.MODULE else CLASS_GROUPS
