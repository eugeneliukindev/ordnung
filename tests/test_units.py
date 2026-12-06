from __future__ import annotations

import textwrap

import libcst
import pytest

from ordnung._internal.source.units import Section, SectionComments, Unit, cut, join

CASES = [
    pytest.param(
        """
        # the comment of a moves with a
        a = 1
        b = 2
        """,
        ["unit:1", "unit:1"],
        id="comment-above-moves-with-member",
    ),
    pytest.param(
        '''
        """The docstring of the module."""

        import os
        ''',
        ["unit:1", "unit:1"],
        id="docstring-of-module",
    ),
    pytest.param(
        """
        from typing import overload

        @overload
        def f(x: int) -> int: ...
        @overload
        def f(x: str) -> str: ...
        def f(x): return x
        """,
        ["unit:1", "unit:3"],
        id="overloads-with-implementation",
    ),
    pytest.param(
        """
        class A:
            @property
            def x(self): return 1

            @x.setter
            def x(self, value): pass

            @x.deleter
            def x(self): pass
        """,
        ["unit:3"],
        id="property-with-setter-and-deleter",
    ),
    pytest.param(
        '''
        x = 1
        """What x is."""
        y: int = 2
        type Z = int
        """What Z is."""
        ''',
        ["unit:2", "unit:1", "unit:2"],
        id="docstring-of-attribute",
    ),
    pytest.param(
        '''
        x = 1

        """A string apart from x."""
        ''',
        ["unit:1", "pinned:1"],
        id="string-apart-is-pinned",
    ),
    pytest.param(
        """
        a = 1
        print(a)
        del a
        nox.options.reuse = True
        settings["debug"] = True
        c, d = 1, 2
        e: int = 1
        f.g: int = 1
        b = 2
        """,
        ["unit:1", "pinned:1", "pinned:1", "pinned:1", "pinned:1", "pinned:1", "unit:1", "pinned:1", "unit:1"],
        id="code-that-runs-is-pinned",
    ),
    pytest.param(
        """
        a = 1; b = 2
        """,
        ["pinned:1"],
        id="semicolons-are-pinned",
    ),
    pytest.param(
        """
        x = 1
        def f(): ...
        x = 2
        """,
        ["pinned:1", "unit:1", "pinned:1"],
        id="name-defined-twice-is-pinned",
    ),
    pytest.param(
        """
        a = 1
        # ordnung: off
        b = 2
        c = 3
        # ordnung: on
        d = 4
        e = 5
        """,
        ["unit:1", "pinned:1", "pinned:1", "pinned:1", "unit:1"],
        id="pragmas-off-and-on",
    ),
    pytest.param(
        """
        a = 1

        # --- helpers ---

        # the comment of b
        b = 2
        """,
        ["unit:1", "section", "unit:1"],
        id="section-comment",
    ),
    pytest.param(
        """
        from typing import TYPE_CHECKING
        if TYPE_CHECKING:
            from os import PathLike
        try:
            import orjson
        except ImportError:
            orjson = None
        if __name__ == "__main__":
            main()
        if DEBUG:
            setup()
        """,
        ["unit:1", "unit:1", "unit:1", "unit:1", "pinned:1"],
        id="blocks-of-imports-move-other-blocks-pinned",
    ),
    pytest.param(
        """
        import sys
        if sys.version_info >= (3, 14):
            import annotationlib
        elif sys.version_info >= (3, 12):
            from typing_extensions import annotationlib
        else:
            annotationlib = None
        try: import orjson
        except ImportError: orjson = None
        if FLAGS:
            for flag in FLAGS:
                import flag
        """,
        ["unit:1", "unit:1", "unit:1", "pinned:1"],
        id="elif-and-one-line-blocks-of-imports",
    ),
    pytest.param(
        """
        type X = int
        def f(): ...
        @cache
        def f(): ...
        type X = str
        """,
        ["pinned:1", "pinned:1", "pinned:1", "pinned:1"],
        id="aliases-and-functions-defined-twice",
    ),
]


@pytest.mark.parametrize(("source", "shape"), CASES)
def test_cut_tells_units_from_barriers(source: str, shape: list[str]) -> None:
    body = _body(source)

    parts = cut(body, SectionComments.BARRIER)

    assert _shape(parts) == shape


@pytest.mark.parametrize(("source", "shape"), CASES)
def test_join_gives_the_source_back(source: str, shape: list[str]) -> None:
    module = libcst.parse_module(textwrap.dedent(source).lstrip())
    parts = cut(module.body, SectionComments.BARRIER)

    joined = module.with_changes(body=join(parts, range(len(parts))))

    assert joined.code == module.code, shape


def test_attached_section_comment_moves_with_member() -> None:
    body = _body(
        """
        a = 1

        # --- helpers ---

        b = 2
        """
    )

    parts = cut(body, SectionComments.ATTACH)

    assert _shape(parts) == ["unit:1", "unit:1"]


def _body(source: str) -> list[libcst.BaseStatement]:
    module = libcst.parse_module(textwrap.dedent(source).lstrip())
    match module.body:
        case [libcst.ClassDef(body=libcst.IndentedBlock(body=body))]:
            return list(body)
        case body:
            return list(body)


def _shape(parts: list[Unit | Section]) -> list[str]:
    return [
        "section" if isinstance(part, Section) else f"{'pinned' if part.pinned else 'unit'}:{len(part.statements)}"
        for part in parts
    ]
