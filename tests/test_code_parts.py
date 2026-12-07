from __future__ import annotations

from textwrap import dedent
from typing import TYPE_CHECKING

import pytest

from ordnung._internal.cli.report import RULES
from ordnung._internal.domain.body import Barrier
from ordnung._internal.domain.conditions import Anything
from ordnung._internal.source.code_parts import SectionComments
from ordnung._internal.source.comments import is_noqa
from ordnung._internal.source.file import SourceFile, TargetVersion

if TYPE_CHECKING:
    from ordnung._internal.domain.body import Body

CASES = [
    pytest.param(
        """
        # the comment of a moves with a
        a = 1
        b = 2
        """,
        ["member", "member"],
        id="comment-above-moves-with-member",
    ),
    pytest.param(
        '''
        """The docstring of the module."""

        import os
        ''',
        ["member", "member"],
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
        ["member", "member"],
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
        ["member"],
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
        ["member", "member", "member"],
        id="docstring-of-attribute",
    ),
    pytest.param(
        '''
        x = 1

        """A string apart from x."""
        ''',
        ["member", "barrier"],
        id="string-apart-is-is_barrier",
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
        [
            "member",
            "barrier",
            "barrier",
            "barrier",
            "barrier",
            "barrier",
            "member",
            "barrier",
            "member",
        ],
        id="code-that-runs-is-is_barrier",
    ),
    pytest.param(
        """
        a = 1; b = 2
        """,
        ["barrier"],
        id="semicolons-are-is_barrier",
    ),
    pytest.param(
        """
        x = 1
        def f(): ...
        x = 2
        """,
        ["barrier", "member", "barrier"],
        id="name-defined-twice-is-is_barrier",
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
        ["member", "barrier", "barrier", "barrier", "member"],
        id="pragmas-off-and-on",
    ),
    pytest.param(
        """
        a = 1

        # --- helpers ---

        # the comment of b
        b = 2
        """,
        ["member", "section", "member"],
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
        ["member", "member", "member", "member", "barrier"],
        id="blocks-of-imports-move-other-blocks-is_barrier",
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
        ["member", "member", "member", "barrier"],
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
        ["barrier", "barrier", "barrier", "barrier"],
        id="aliases-and-functions-defined-twice",
    ),
]


@pytest.mark.parametrize(("source", "shape"), CASES)
def test_body_is_cut_into_members_and_barriers(source: str, shape: list[str]) -> None:
    body = _body(source, SectionComments.BARRIER)

    assert _shape(body) == shape


def test_attached_section_comment_moves_with_member() -> None:
    body = _body(
        """
        a = 1

        # --- helpers ---

        b = 2
        """,
        SectionComments.ATTACH,
    )

    assert _shape(body) == ["member", "member"]


def test_noqa_obeys_every_code_ordnung_reports() -> None:
    noqas = [f"# noqa: {rule.code}" for rule in RULES]

    obeyed = [is_noqa(noqa) for noqa in noqas]

    assert all(obeyed)


def _body(source: str, section_comments: SectionComments) -> Body:
    """The body of the one class of a source, or of the module when it holds no class alone."""
    read = SourceFile.read(
        dedent(source).lstrip().encode(),
        section_comments=section_comments,
        target_version=TargetVersion.PY312,
        registers=~Anything(),
    )
    classes = [body for body in read.bodies if body.owner is not None]
    return (
        classes[0]
        if len(read.bodies) == len(classes) + 1 and len(classes) == 1 and len(read.bodies[-1].parts) == 1
        else read.bodies[-1]
    )


def _shape(body: Body) -> list[str]:
    return [part.holds.value if isinstance(part.holds, Barrier) else "member" for part in body.parts]
