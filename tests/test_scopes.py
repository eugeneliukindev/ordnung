from __future__ import annotations

import ast
from textwrap import dedent

import pytest

from ordnung._internal.source.scopes import Scopes


@pytest.mark.parametrize(
    ("source", "name", "line", "expected"),
    [
        pytest.param("def f():\n    return X\nX = 1", "X", 2, [3], id="later-name-seen-in-function"),
        pytest.param("Y = X\nX = 1", "X", 1, [], id="later-name-unseen-in-module"),
        pytest.param("X = 1\nX = X + 1", "X", 2, [1], id="name-bound-on-its-line-unseen"),
        pytest.param("f = lambda: X\nX = 1", "X", 1, [2], id="lambda-runs-later"),
        pytest.param("class A:\n    b = X\nX = 1", "X", 2, [3], id="class-inside-sees-module"),
        pytest.param(
            "class A:\n    c = 1\n    d = [c for _ in range(1)]", "c", 3, [], id="comprehension-blind-to-class"
        ),
        pytest.param("class A:\n    c = [1]\n    e = [i for i in c]", "c", 3, [2], id="first-iterable-sees-class"),
        pytest.param(
            "import json\nclass A:\n    def json(self, loads=json.loads): ...",
            "json",
            3,
            [1],
            id="definition-bound-once-made",
        ),
        pytest.param("def f():\n    global X\n    return X\nX = 1", "X", 3, [4], id="global"),
        pytest.param(
            "def f():\n    x = 1\n    def g():\n        nonlocal x\n        return x\n    return g",
            "x",
            5,
            [2],
            id="nonlocal",
        ),
        pytest.param("try:\n    pass\nexcept E as error:\n    print(error)", "error", 4, [3], id="except-name"),
        pytest.param("[y := 1 for _ in range(2)]\nprint(y)", "y", 2, [1], id="walrus-binds-around"),
        pytest.param("match v:\n    case {'a': a, **rest}:\n        print(rest)", "rest", 3, [2], id="match-rest"),
        pytest.param("match v:\n    case [*others]:\n        print(others)", "others", 3, [2], id="match-star"),
        pytest.param("match v:\n    case int() as number:\n        print(number)", "number", 3, [2], id="match-as"),
        pytest.param("type A = B\nclass B: ...", "B", 1, [2], id="type-alias-lazy"),
        pytest.param("class Box[T: Late]: ...\nclass Late: ...", "Late", 1, [2], id="type-parameter-lazy"),
        pytest.param("def f[**P, *Ts](*args: P.args): ...", "P", 1, [], id="type-parameter-no-name-of-the-module"),
        pytest.param("X = 1\ndel X", "X", 2, [1], id="del-reads"),
        pytest.param("async def f():\n    return X\nX = 1", "X", 2, [3], id="async-function"),
        pytest.param("{k: v for k, v in X}\nX = 1", "X", 1, [], id="dict-comprehension"),
        pytest.param("({x for x in Y}, (z for z in Y))\nY = 1", "Y", 1, [], id="set-and-generator"),
        pytest.param(
            "match v:\n    case [*_] | {'a': 1} | _:\n        pass\ntry:\n    pass\nexcept E:\n    pass\n"
            "def f(*, a): ...\n[y for x in X for y in x]\nX = 1",
            "X",
            9,
            [],
            id="nameless-patterns-handlers-and-arguments",
        ),
    ],
)
def test_name_read_refers_to_the_bindings_python_sees(source: str, name: str, line: int, expected: list[int]) -> None:
    scopes = Scopes(ast.parse(dedent(source)))
    access = next(access for access in scopes.accesses if access.name == name and access.line == line)

    _, bindings = scopes.resolve(access.name, access.scope, line=access.line)

    assert [binding.line for binding in bindings] == expected


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param("import os\nos.path.join", ["os.path.join"], id="import"),
        pytest.param("import a.b\na.b.c", ["a.b.c"], id="dotted-import"),
        pytest.param("import a.b as c\nc.d", ["a.b.d"], id="aliased-import"),
        pytest.param("from . import rel\nrel.f", [".rel.f"], id="relative-import"),
        pytest.param("from .pkg import thing as other\nother", [".pkg.thing"], id="relative-from-a-package"),
        pytest.param("from x import *\nstar", [], id="star-import"),
        pytest.param("print", ["builtins.print"], id="builtin"),
        pytest.param("unknown.thing", [], id="unknown"),
        pytest.param("def local(): ...\nlocal", ["local"], id="name-of-the-module"),
        pytest.param(
            "try:\n    import json\nexcept ImportError:\n    import simplejson as json\njson.dumps",
            ["json.dumps", "simplejson.dumps"],
            id="either-import",
        ),
        pytest.param("import functools\nfunctools.partial(f)()", ["functools.partial"], id="call-of-a-call"),
        pytest.param("import typing\ntyping.ClassVar[int]", ["typing.ClassVar"], id="subscript"),
    ],
)
def test_qualified_names_of_a_name_read_in_the_module(source: str, expected: list[str]) -> None:
    module = ast.parse(source)
    scopes = Scopes(module)
    last = module.body[-1]
    assert isinstance(last, ast.Expr)

    names = scopes.qualified_names(last.value, scopes.module, line=last.lineno)

    assert names == expected


def test_qualified_name_of_a_name_of_a_class_goes_by_the_class() -> None:
    module = ast.parse("class A:\n    x = 1\n    y = x")
    scopes = Scopes(module)
    class_ = module.body[0]
    assert isinstance(class_, ast.ClassDef)
    assignment = class_.body[1]
    assert isinstance(assignment, ast.Assign)

    names = scopes.qualified_names(assignment.value, scopes.of_class[class_], line=assignment.lineno)

    assert names == ["A.x"]
