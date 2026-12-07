"""Where a node of a module stands: which statement of a body holds it, and which annotation."""

from __future__ import annotations

import bisect
import operator
from typing import TYPE_CHECKING

import libcst.metadata

from ordnung._internal.source.code_parts import CodePart

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from ordnung._internal.source.code_parts import CodeSection

type _Place = tuple[int, int]  # a line from 1 and a column from 0
type _Owner = libcst.AnnAssign | libcst.FunctionDef  # what an annotation annotates: an assignment, or a function


class Places:
    """The places of the nodes of a module, and the annotations noted so far, each with what it annotates."""

    __slots__ = ("_annotations", "_range_of")

    def __init__(self, range_of: Callable[[libcst.CSTNode], libcst.metadata.CodeRange]) -> None:
        """Take where libcst found each node."""
        self._range_of = range_of
        self._annotations: list[tuple[_Place, _Place, _Owner]] = []  # in the order of the source

    def note_annotation(self, annotation: libcst.Annotation, owner: _Owner) -> None:
        """Note an annotation, of an assignment or of a parameter or the return of a function."""
        start, end = self._span(annotation)
        bisect.insort(self._annotations, (start, end, owner), key=operator.itemgetter(0))

    def annotation_holding(self, node: libcst.CSTNode) -> _Owner | None:
        """What the annotation a node is in annotates; `None` for a node in no annotation noted."""
        start, end = self._span(node)
        position = bisect.bisect_right(self._annotations, start, key=operator.itemgetter(0)) - 1
        if position < 0:  # pragma: no cover  # asked of a node in an annotation, which the visit noted before
            return None
        _, annotation_end, owner = self._annotations[position]
        return owner if end <= annotation_end else None

    def statements_of(self, parts: Sequence[CodePart | CodeSection]) -> Statements:
        """The statements of a body, by the parts and sections it was cut into."""
        return Statements(parts, self._span)

    def _span(self, node: libcst.CSTNode) -> tuple[_Place, _Place]:
        code_range = self._range_of(node)
        return (code_range.start.line, code_range.start.column), (code_range.end.line, code_range.end.column)


class Statements:
    """The statements of a body, each with the index of the part that holds it, and the part that holds a node."""

    __slots__ = ("_span", "_spans", "_starts", "_statements")

    def __init__(
        self,
        parts: Sequence[CodePart | CodeSection],
        span: Callable[[libcst.CSTNode], tuple[_Place, _Place]],
    ) -> None:
        """Take the parts and sections of a body, and where a node is."""
        self._span = span
        self._statements = [
            (statement, index)
            for index, part in enumerate(parts)
            if isinstance(part, CodePart)
            for statement in part.statements
        ]
        self._spans = sorted(
            (span(_first_line_of(statement))[0], span(statement)[1], index) for statement, index in self._statements
        )
        self._starts = [start for start, _, _ in self._spans]

    def unit_holding(self, node: libcst.CSTNode) -> int | None:
        """The index of the part a node is in; `None` for a node outside the parts of the body."""
        start, end = self._span(node)
        position = bisect.bisect_right(self._starts, start) - 1
        if position < 0:  # pragma: no cover  # a name of a body is read in the body, after its first statement
            return None
        _, statement_end, index = self._spans[position]
        return index if end <= statement_end else None

    def __iter__(self) -> Iterator[tuple[libcst.BaseStatement, int]]:
        """Each statement, with the index of the part that holds it."""
        return iter(self._statements)


def _first_line_of(statement: libcst.BaseStatement) -> libcst.CSTNode:
    """What a statement starts with: its first decorator, which libcst leaves out of the place of a definition."""
    match statement:
        case libcst.FunctionDef(decorators=[first, *_]) | libcst.ClassDef(decorators=[first, *_]):
            return first
        case _:
            return statement
