from __future__ import annotations

import textwrap
from typing import TYPE_CHECKING, ClassVar, override

import libcst
import pytest
from libcst.metadata import MetadataWrapper, QualifiedName, QualifiedNameProvider

from ordnung._internal.domain.groups import CLASS_GROUPS, MODULE_GROUPS, BuiltinGroup, classify
from ordnung._internal.source.members import MemberReader

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    from libcst.metadata.base_provider import ProviderT

    from ordnung._internal.domain.member import Member


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param('"""The module."""', {"docstring"}, id="docstring"),
        pytest.param("import os", {"import"}, id="import"),
        pytest.param("from __future__ import annotations", {"future-import"}, id="future-import"),
        pytest.param(
            "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    import os",
            {"type-checking"},
            id="type-checking",
        ),
        pytest.param("try:\n    import orjson\nexcept ImportError:\n    orjson = None", {"import"}, id="import-block"),
        pytest.param(
            "try:\n    import orjson\nexcept ImportError as error:\n    raise RuntimeError('orjson') from error",
            {"import"},
            id="import-block-of-an-extra",
        ),
        pytest.param("__all__ = ['f']", {"dunder-variable"}, id="dunder-variable"),
        pytest.param("from typing import TypeVar\nT = TypeVar('T')", {"type-var", "constant"}, id="type-var"),
        pytest.param("type Pair = tuple[int, int]", {"type-alias"}, id="type-statement"),
        pytest.param("import typing as t\nMaybe = t.Optional[int]", {"type-alias"}, id="type-alias-by-value"),
        pytest.param("from typing import NewType\nUserId = NewType('UserId', int)", {"new-type"}, id="new-type"),
        pytest.param("TIMEOUT = 10", {"constant"}, id="constant"),
        pytest.param("from typing import Final\ntimeout: Final = 10", {"constant"}, id="constant-by-final"),
        pytest.param("_TIMEOUT = 10", {"private-constant", "private-variable"}, id="private-constant"),
        pytest.param("logger = make()", {"variable"}, id="variable"),
        pytest.param("_cache = {}", {"private-variable"}, id="private-variable"),
        pytest.param("def _parse(): ...\nparse = _parse", {"alias"}, id="alias"),
        pytest.param("class User: ...", {"class"}, id="class"),
        pytest.param("class _User: ...", {"private-class"}, id="private-class"),
        pytest.param("from typing import Protocol\nclass Reader(Protocol): ...", {"protocol"}, id="protocol"),
        pytest.param("import enum\nclass Color(enum.StrEnum): ...", {"enum"}, id="enum"),
        pytest.param("class Refused(ValueError): ...", {"exception"}, id="exception"),
        pytest.param("class Refused(MyError): ...", {"exception"}, id="exception-by-name-of-base"),
        pytest.param("from typing import TypedDict\nclass Row(TypedDict): ...", {"typed-dict"}, id="typed-dict"),
        pytest.param(
            "from typing import TypedDict\nRow = TypedDict('Row', {'id': int})",
            {"typed-dict", "variable"},
            id="functional-typed-dict",
        ),
        pytest.param(
            "from collections import namedtuple\nPoint = namedtuple('Point', 'x y')",
            {"named-tuple", "variable"},
            id="functional-named-tuple",
        ),
        pytest.param(
            "from dataclasses import dataclass\n@dataclass(frozen=True)\nclass Point: ...",
            {"dataclass"},
            id="dataclass",
        ),
        pytest.param("import abc\nclass Base(abc.ABC): ...", {"abstract-class"}, id="abstract-class"),
        pytest.param("class Base(metaclass=abc.ABCMeta): ...", {"abstract-class"}, id="abstract-class-by-metaclass"),
        pytest.param("class Registry(type): ...", {"metaclass"}, id="metaclass"),
        pytest.param("def load(): ...", {"function"}, id="function"),
        pytest.param("async def load(): ...", {"function"}, id="async-function"),
        pytest.param("def _load(): ...", {"private-function"}, id="private-function"),
        pytest.param("def __getattr__(name): ...", {"dunder-function"}, id="dunder-function"),
        pytest.param("import pytest\n@pytest.fixture\ndef db(): ...", {"fixture"}, id="fixture"),
        pytest.param("def test_load(): ...", {"test"}, id="test"),
        pytest.param("from fastapi import FastAPI\napp = FastAPI()", {"app"}, id="app"),
        pytest.param("import flask\nbp = flask.Blueprint('shop', __name__)", {"app"}, id="blueprint"),
        pytest.param("@app.get('/')\ndef index(): ...", {"endpoint"}, id="endpoint"),
        pytest.param("import click\n@click.command()\ndef main(): ...", {"endpoint"}, id="command"),
        pytest.param("import pytest\n@pytest.hookimpl\ndef pytest_configure(config): ...", {"endpoint"}, id="hook"),
        pytest.param(
            "import warnings\n@warnings.deprecated('use load')\ndef read(): ...", {"deprecated"}, id="deprecated"
        ),
        pytest.param("import logging\nlogger = logging.getLogger(__name__)", {"logger"}, id="logger"),
        pytest.param(
            "from structlog import get_logger\n_LOGGER = get_logger()",
            {"private-logger", "private-constant", "private-variable"},
            id="private-logger",
        ),
        pytest.param("if __name__ == '__main__':\n    main()", {"main-block"}, id="main-block"),
        pytest.param("print('hello')", set[str](), id="code-that-runs"),
    ],
)
def test_member_of_module_gets_its_group(source: str, expected: set[str]) -> None:
    member = _last_member(source, in_class=False)

    groups = classify(member, MODULE_GROUPS)

    assert _names(groups) == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param('"""The class."""', {"docstring"}, id="docstring"),
        pytest.param("name: str", {"field"}, id="field"),
        pytest.param("name: str = ''", {"field"}, id="field-with-default"),
        pytest.param("from typing import ClassVar\nregistry: ClassVar[dict] = {}", {"class-variable"}, id="class-var"),
        pytest.param("objects = Manager()", {"class-variable"}, id="class-variable"),
        pytest.param("__slots__ = ('name',)", {"dunder-variable"}, id="dunder-variable"),
        pytest.param("TIMEOUT = 10", {"constant"}, id="constant"),
        pytest.param("class Meta: ...", {"nested-class"}, id="nested-class"),
        pytest.param("def save(self): ...", {"method"}, id="method"),
        pytest.param("def __call__(self): ...", {"dunder-method"}, id="dunder-method"),
        pytest.param("def __init__(self): ...", {"lifecycle"}, id="lifecycle"),
        pytest.param("def __rshift__(self, other): ...", {"operator"}, id="operator"),
        pytest.param("async def __aexit__(self, *_): ...", {"context-manager"}, id="context-manager"),
        pytest.param("@property\ndef title(self): ...", {"property"}, id="property"),
        pytest.param(
            "import functools\n@functools.cached_property\ndef title(self): ...",
            {"property"},
            id="cached-property",
        ),
        pytest.param("def _get(self): ...\ntitle = property(_get)", {"property"}, id="property-by-assignment"),
        pytest.param("@classmethod\ndef load(cls): ...", {"classmethod"}, id="classmethod"),
        pytest.param("@staticmethod\ndef parse(): ...", {"staticmethod"}, id="staticmethod"),
        pytest.param(
            "from abc import abstractmethod\n@abstractmethod\ndef run(self): ...", {"abstract-method"}, id="abc"
        ),
        pytest.param("def values(self): ...\n__iter__ = values", {"method-alias", "container"}, id="method-alias"),
        pytest.param("def _check(self): ...", {"private-method"}, id="private-method"),
        pytest.param("def __check(self): ...", {"mangled-method"}, id="mangled-method"),
        pytest.param(
            "import abc\n@classmethod\n@abc.abstractmethod\ndef make(cls): ...",
            {"abstract-method", "classmethod"},
            id="on-two-branches",
        ),
        pytest.param("x = 1\ny = x + 1", {"class-variable"}, id="plain-assignment"),
        pytest.param("import pytest\n@pytest.fixture\ndef db(self): ...", {"fixture"}, id="fixture"),
        pytest.param("def test_load(self): ...", {"test"}, id="test"),
        pytest.param("from typing import override\n@override\ndef save(self): ...", {"override"}, id="override"),
        pytest.param(
            "from typing_extensions import deprecated\n@deprecated('use load')\ndef read(self): ...",
            {"deprecated"},
            id="deprecated",
        ),
    ],
)
def test_member_of_class_gets_its_group(body: str, expected: set[str]) -> None:
    member = _last_member(_in_class(body), in_class=True)

    groups = classify(member, CLASS_GROUPS)

    assert _names(groups) == expected


@pytest.mark.parametrize(
    ("body", "expected"),
    [
        pytest.param("RED = 1", {"field"}, id="member"),
        pytest.param("_ignore_ = ['x']", {"sunder-variable"}, id="sunder-variable"),
        pytest.param("@classmethod\ndef _missing_(cls, value): ...", {"classmethod", "sunder-method"}, id="sunder"),
    ],
)
def test_assignment_in_enum_is_field(body: str, expected: set[str]) -> None:
    member = _last_member(_in_class(body), in_class=True, assignments_are_fields=True)

    groups = classify(member, CLASS_GROUPS)

    assert _names(groups) == expected


class _LastMember(libcst.CSTVisitor):
    METADATA_DEPENDENCIES: ClassVar[Collection[ProviderT]] = (QualifiedNameProvider,)

    def __init__(self, *, in_class: bool, assignments_are_fields: bool) -> None:
        super().__init__()

        self.in_class = in_class
        self.assignments_are_fields = assignments_are_fields

        self.member: Member | None = None

    @override
    def visit_Module(self, node: libcst.Module) -> None:
        body: Sequence[libcst.BaseStatement] = node.body
        if self.in_class:
            match node.body[-1]:
                case libcst.ClassDef(body=libcst.IndentedBlock(body=inner)):
                    body = inner
                case other:
                    raise AssertionError(other)

        names = MemberReader(qualified_names=self._names, member_names=frozenset(), assignments_are_fields=False)
        members = frozenset(names.read(statement).name for statement in body)

        reader = MemberReader(
            qualified_names=self._names,
            member_names=members,
            assignments_are_fields=self.assignments_are_fields,
        )
        self.member = reader.read(body[-1])

    def _names(self, node: libcst.CSTNode) -> set[QualifiedName]:
        return set(self.get_metadata(QualifiedNameProvider, node, set()))


def _in_class(body: str) -> str:
    """The lines of a body inside a class `C`, its imports above the class."""
    lines = body.splitlines()

    imports = [line for line in lines if line.startswith(("import ", "from "))]
    members = [f"    {line}" for line in lines if not line.startswith(("import ", "from "))]

    return "\n".join([*imports, "class C:", *members])


def _last_member(source: str, *, in_class: bool, assignments_are_fields: bool = False) -> Member:
    wrapper = MetadataWrapper(libcst.parse_module(textwrap.dedent(source)))
    reader = _LastMember(in_class=in_class, assignments_are_fields=assignments_are_fields)

    wrapper.visit(reader)

    assert reader.member is not None
    return reader.member


def _names(groups: frozenset[BuiltinGroup]) -> set[str]:
    return {kind.name for kind in groups}
