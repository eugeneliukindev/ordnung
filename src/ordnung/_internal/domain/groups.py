"""The built-in groups: what a member of a module or of a class is.

Each group is one row: its name, its parent and its condition. A condition is tried only when the parent matches, so it
says only what sets the group apart from its parent. A parent comes before its children in a table.

Below most groups stands a variant of it for private names, `private-<group>`, and in a class one for mangled names
below that, `mangled-<group>`.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING, override

from ordnung._internal.domain.body import BodyKind
from ordnung._internal.domain.conditions import (
    Annotated,
    Assigned,
    Condition,
    DecoratedBy,
    Inherits,
    Is,
    Metaclass,
    Named,
    RefersToMember,
    RoleIs,
    UpperCase,
    Visible,
)
from ordnung._internal.domain.member import MemberRole, Statement, Visibility

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

    from ordnung._internal.domain.member import Member


_FINAL = Annotated("typing*.Final")
_FIXTURE = DecoratedBy("pytest.fixture", "pytest_asyncio.fixture")
# `warnings`, `typing_extensions` and the like
_DEPRECATED = DecoratedBy("*.deprecated", "deprecated")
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


@dataclass(frozen=True, slots=True, kw_only=True, eq=False)
class BuiltinGroup:
    """A built-in group, a node of the tree of groups."""

    name: str
    parent: BuiltinGroup | None
    condition: Condition
    # the group whose members of one kind of name it holds, as `_x` or `_x_`
    variant_of: BuiltinGroup | None = None

    @property
    def depth(self) -> int:
        """How far down the tree the group is: a group with no parent is at 0, a variant as deep as its group."""
        if self.variant_of is not None:
            return self.variant_of.depth
        return 0 if self.parent is None else self.parent.depth + 1

    def matches(self, member: Member) -> bool:
        """Whether a member is of the group: it meets the condition of the group and of each group above it."""
        return (self.parent is None or self.parent.matches(member)) and self.condition.matches(member)


_DOCSTRING = BuiltinGroup(name="docstring", parent=None, condition=Is(Statement.DOCSTRING))
_PRIVATE = Visible(Visibility.PRIVATE, Visibility.MANGLED)

_IMPORT = BuiltinGroup(name="import", parent=None, condition=Is(Statement.IMPORT, Statement.TYPE_CHECKING_BLOCK))
_FUTURE_IMPORT = BuiltinGroup(name="future-import", parent=_IMPORT, condition=Named("__future__"))
_TYPE_CHECKING = BuiltinGroup(name="type-checking", parent=_IMPORT, condition=Is(Statement.TYPE_CHECKING_BLOCK))

_MODULE_VARIABLE = BuiltinGroup(
    name="variable",
    parent=None,
    condition=Is(Statement.ASSIGNMENT, Statement.ANNOTATION, Statement.TYPE_ALIAS),
)
_DUNDER_VARIABLE = BuiltinGroup(name="dunder-variable", parent=_MODULE_VARIABLE, condition=Visible(Visibility.DUNDER))

_TYPE_ALIAS = BuiltinGroup(
    name="type-alias",
    parent=_MODULE_VARIABLE,
    condition=Is(Statement.TYPE_ALIAS)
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
_TYPE_PARAMETER = BuiltinGroup(
    name="type-parameter",
    parent=_TYPE_ALIAS,
    condition=Assigned("typing*.TypeVar", "typing*.ParamSpec", "typing*.TypeVarTuple"),
)
_NEW_TYPE = BuiltinGroup(name="new-type", parent=_TYPE_ALIAS, condition=Assigned("typing*.NewType"))

_MODULE_CONSTANT = BuiltinGroup(name="constant", parent=_MODULE_VARIABLE, condition=UpperCase() | _FINAL)
_ALIAS = BuiltinGroup(name="alias", parent=_MODULE_VARIABLE, condition=Is(Statement.ASSIGNMENT) & RefersToMember())
LOGGER = BuiltinGroup(
    name="logger",
    parent=_MODULE_VARIABLE,
    condition=Assigned("logging.getLogger", "structlog.get_logger", "structlog.stdlib.get_logger"),
)
APP = BuiltinGroup(
    name="app",
    parent=_MODULE_VARIABLE,
    condition=Assigned(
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

_CLASS = BuiltinGroup(name="class", parent=None, condition=Is(Statement.CLASS) | Assigned(*_FUNCTIONAL_CLASSES))
_PROTOCOL = BuiltinGroup(name="protocol", parent=_CLASS, condition=Inherits("typing*.Protocol"))
ENUM = BuiltinGroup(name="enum", parent=_CLASS, condition=Inherits("enum.*Enum", "enum.*Flag"))
_EXCEPTION = BuiltinGroup(name="exception", parent=_CLASS, condition=Inherits("*Error", "*Exception", "*Warning"))

_TYPED_DICT = BuiltinGroup(
    name="typed-dict",
    parent=_CLASS,
    condition=Inherits("typing*.TypedDict") | Assigned("typing*.TypedDict"),
)
_NAMED_TUPLE = BuiltinGroup(
    name="named-tuple",
    parent=_CLASS,
    condition=Inherits("typing*.NamedTuple") | Assigned("typing*.NamedTuple", "collections.namedtuple"),
)
DATACLASS_DECORATORS = ("dataclasses.dataclass", "pydantic.dataclasses.dataclass")
ATTRS_DECORATORS = (
    "attrs.define",
    "attrs.mutable",
    "attrs.frozen",
    "attr.s",
    "attr.attrs",
    "attr.define",
    "attr.frozen",
    "attr.mutable",
)
_DATACLASS = BuiltinGroup(
    name="dataclass",
    parent=_CLASS,
    condition=DecoratedBy(*DATACLASS_DECORATORS, *ATTRS_DECORATORS),
)

_ABSTRACT_CLASS = BuiltinGroup(
    name="abstract-class", parent=_CLASS, condition=Inherits("abc.ABC") | Metaclass("abc.ABCMeta")
)
_METACLASS = BuiltinGroup(name="metaclass", parent=_CLASS, condition=Inherits("type", "abc.ABCMeta", "enum.EnumType"))

_FUNCTION = BuiltinGroup(name="function", parent=None, condition=Is(Statement.FUNCTION))
_DUNDER_FUNCTION = BuiltinGroup(name="dunder-function", parent=_FUNCTION, condition=Visible(Visibility.DUNDER))
_FIXTURE_FUNCTION = BuiltinGroup(name="fixture", parent=_FUNCTION, condition=_FIXTURE)
_TEST_FUNCTION = BuiltinGroup(name="test", parent=_FUNCTION, condition=Named("test*"))
_DEPRECATED_FUNCTION = BuiltinGroup(name="deprecated", parent=_FUNCTION, condition=_DEPRECATED)
_ENDPOINT = BuiltinGroup(
    name="endpoint",
    parent=_FUNCTION,
    condition=DecoratedBy(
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

_MAIN_BLOCK = BuiltinGroup(name="main-block", parent=None, condition=Is(Statement.MAIN))

_MODULE_PRIVATE = tuple(
    BuiltinGroup(name=f"private-{group.name}", parent=group, condition=_PRIVATE, variant_of=group)
    for group in (
        _MODULE_VARIABLE,
        _TYPE_ALIAS,
        _TYPE_PARAMETER,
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
    _IMPORT,
    _FUTURE_IMPORT,
    _TYPE_CHECKING,
    _MODULE_VARIABLE,
    _DUNDER_VARIABLE,
    _TYPE_ALIAS,
    _TYPE_PARAMETER,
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
    _DUNDER_FUNCTION,
    _FIXTURE_FUNCTION,
    _TEST_FUNCTION,
    _ENDPOINT,
    _DEPRECATED_FUNCTION,
    _MAIN_BLOCK,
    *_MODULE_PRIVATE,
)

_SPECIAL = Visible(Visibility.DUNDER, Visibility.SUNDER)
IS_FIELD = RoleIs(MemberRole.FIELD)
IS_ENUM_MEMBER = RoleIs(MemberRole.ENUM_MEMBER)
_IS_METHOD_ASSIGNED = Is(Statement.ASSIGNMENT) & (Assigned(*_PROPERTY) | RefersToMember())

_ATTRIBUTE = BuiltinGroup(
    name="attribute",
    parent=None,
    condition=IS_ENUM_MEMBER | (Is(Statement.ASSIGNMENT, Statement.ANNOTATION) & ~_IS_METHOD_ASSIGNED),
)
_FIELD = BuiltinGroup(name="field", parent=_ATTRIBUTE, condition=IS_FIELD)
_ENUM_MEMBER = BuiltinGroup(name="enum-member", parent=_ATTRIBUTE, condition=IS_ENUM_MEMBER)
_CLASS_DUNDER_VARIABLE = BuiltinGroup(name="dunder-variable", parent=_ATTRIBUTE, condition=_SPECIAL)
_SUNDER_VARIABLE = BuiltinGroup(
    name="sunder-variable",
    parent=_CLASS_DUNDER_VARIABLE,
    condition=Visible(Visibility.SUNDER),
    variant_of=_CLASS_DUNDER_VARIABLE,
)
_IS_CONSTANT = (UpperCase() | _FINAL) & ~IS_FIELD & ~IS_ENUM_MEMBER & ~_SPECIAL
_CLASS_VARIABLE = BuiltinGroup(
    name="class-variable", parent=_ATTRIBUTE, condition=RoleIs(MemberRole.CLASS_VARIABLE) & ~_IS_CONSTANT
)
_CLASS_CONSTANT = BuiltinGroup(name="constant", parent=_ATTRIBUTE, condition=_IS_CONSTANT)

_NESTED_CLASS = BuiltinGroup(name="nested-class", parent=None, condition=Is(Statement.CLASS) & ~IS_ENUM_MEMBER)

_METHOD = BuiltinGroup(
    name="method",
    parent=None,
    condition=(Is(Statement.FUNCTION) | _IS_METHOD_ASSIGNED) & ~IS_ENUM_MEMBER,
)
_DUNDER_METHOD = BuiltinGroup(name="dunder-method", parent=_METHOD, condition=Visible(Visibility.DUNDER))

_DUNDER_GROUPS = tuple(
    BuiltinGroup(name=name, parent=_DUNDER_METHOD, condition=Named(*(f"__{method}__" for method in methods)))
    for name, methods in (
        ("initialization", ("new", "init", "post_init")),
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
    condition=Visible(Visibility.SUNDER),
    variant_of=_METHOD,
)
_PROPERTY_KIND = BuiltinGroup(name="property", parent=_METHOD, condition=DecoratedBy(*_PROPERTY) | Assigned(*_PROPERTY))
_CLASSMETHOD = BuiltinGroup(name="classmethod", parent=_METHOD, condition=DecoratedBy("classmethod"))
_STATICMETHOD = BuiltinGroup(name="staticmethod", parent=_METHOD, condition=DecoratedBy("staticmethod"))
_ABSTRACT_METHOD = BuiltinGroup(name="abstract-method", parent=_METHOD, condition=DecoratedBy("abc.abstractmethod"))
_METHOD_ALIAS = BuiltinGroup(name="method-alias", parent=_METHOD, condition=Is(Statement.ASSIGNMENT) & RefersToMember())
_FIXTURE_METHOD = BuiltinGroup(name="fixture", parent=_METHOD, condition=_FIXTURE)
_TEST_METHOD = BuiltinGroup(name="test", parent=_METHOD, condition=Named("test*"))
_OVERRIDE = BuiltinGroup(name="override", parent=_METHOD, condition=DecoratedBy("typing*.override"))
_DEPRECATED_METHOD = BuiltinGroup(name="deprecated", parent=_METHOD, condition=_DEPRECATED)

_CLASS_PRIVATE = tuple(
    (
        group,
        BuiltinGroup(name=f"private-{group.name}", parent=group, condition=_PRIVATE, variant_of=group),
    )
    for group in (
        _ATTRIBUTE,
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
    BuiltinGroup(name=f"mangled-{group.name}", parent=private, condition=Visible(Visibility.MANGLED), variant_of=group)
    for group, private in _CLASS_PRIVATE
)

CLASS_GROUPS = (
    _DOCSTRING,
    _ATTRIBUTE,
    _ENUM_MEMBER,
    _FIELD,
    _CLASS_VARIABLE,
    _CLASS_DUNDER_VARIABLE,
    _SUNDER_VARIABLE,
    _CLASS_CONSTANT,
    _NESTED_CLASS,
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
    def matches(self, member: Member) -> bool:
        return any(group.matches(member) for group in self._groups)


def classify(member: Member, groups: Sequence[BuiltinGroup]) -> frozenset[BuiltinGroup]:
    """The deepest groups a member matches, one on each branch of the tree it matches."""
    matching: set[BuiltinGroup] = set()
    for group in groups:
        if (group.parent is None or group.parent in matching) and group.condition.matches(member):
            matching.add(group)

    return frozenset(matching - {child.parent for child in matching})


def builtin_groups(kind: BodyKind) -> Sequence[BuiltinGroup]:
    """The built-in groups of a module or of a class, a parent before its children."""
    return MODULE_GROUPS if kind is BodyKind.MODULE else CLASS_GROUPS


@cache
def builtin_groups_by_name(kind: BodyKind) -> Mapping[str, BuiltinGroup]:
    """The built-in groups of a module or of a class, by their names."""
    return {group.name: group for group in builtin_groups(kind)}
