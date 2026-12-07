"""What a unit of a body needs defined above it as the module is imported."""

from __future__ import annotations

import bisect
import collections
import enum
from typing import TYPE_CHECKING

import libcst.matchers  # noqa: WPS301 - a submodule of libcst, named in full
import libcst.metadata  # noqa: WPS301 - it names libcst too

from ordnung._internal.source.members import bound_names
from ordnung._internal.source.units import Unit

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

    from ordnung._internal.source.units import Section


class TargetVersion(enum.StrEnum):
    """The oldest Python the code runs on."""

    PY312 = "py312"
    PY313 = "py313"
    PY314 = "py314"
    PY315 = "py315"

    @property
    def minor(self) -> int:
        """The minor version: 12 of `py312`."""
        return int(self.value.removeprefix("py3"))

    @property
    def lazy_annotations(self) -> bool:
        """Whether Python evaluates annotations only when they are read: from 3.14 on, by PEP 649."""
        return self not in {TargetVersion.PY312, TargetVersion.PY313}


def needs(  # noqa: PLR0913, WPS211, WPS231 - the body and how to read its nodes; each kind of read, decided in place
    parts: Sequence[Unit | Section],
    scope: libcst.metadata.Scope,
    *,
    range_of: Callable[[libcst.CSTNode], libcst.metadata.CodeRange],
    annotation_of: Callable[[libcst.CSTNode], libcst.AnnAssign | libcst.FunctionDef | None],
    eager_annotations: bool,
    registers: Callable[[libcst.FunctionDef], bool],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a unit and a later one that needs a name it defines at import.

    A name is needed at import when it is read in the body itself or in a class inside it, not in a function: there
    it is read only once the function is called. A function or a class read at import may be called: the names its
    functions read are needed then too, and so on. An annotation counts when Python evaluates it as it defines what
    it annotates (`eager_annotations`), when it annotates a field of a class, which a library may read as the class
    is made, or when it annotates a function whose decorator may read it as it registers the function (`registers`).
    `annotation_of` tells what the annotation a node is in annotates: an assignment, or a function by a parameter or
    its return.
    """
    index = _PartIndex(parts, range_of)
    eager: dict[int, set[int]] = collections.defaultdict(set)
    lazy: dict[int, set[int]] = collections.defaultdict(set)

    for definer, access in _accesses(scope, index):
        user = index.part_of(access.node)
        if user is None or user == definer:
            continue
        if not _runs_at_import(access, scope):
            lazy[user].add(definer)
        elif not access.is_annotation or _counts_at_import(access, annotation_of, eager_annotations, registers):
            eager[user].add(definer)

    # a class that calls a function of its own body as it is made runs that function at import
    for caller, part in enumerate(parts):
        if isinstance(part, Unit) and _calls_own_function(part.statements[0]):
            eager[caller] |= lazy[caller]

    # a name defined below the one that reads it at import fails already: there is no order to keep
    return {(needed, user) for user in eager for needed in _closure(eager[user], lazy) if needed < user}


def reads(
    parts: Sequence[Unit | Section],
    scope: libcst.metadata.Scope,
    *,
    range_of: Callable[[libcst.CSTNode], libcst.metadata.CodeRange],
    owners: frozenset[str],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a unit and another that reads what it defines, at import or later.

    A unit reads a name the body defines, or an attribute of one of `owners`, such as `self.save` in a class.
    """
    index = _PartIndex(parts, range_of)
    found = {
        (definer, user)
        for definer, access in _accesses(scope, index)
        if (user := index.part_of(access.node)) is not None and user != definer
    }
    if not owners:
        return found

    definers = {name: definer for statement, definer in index.statements() for name in bound_names(statement)}
    owned = libcst.matchers.Attribute(value=libcst.matchers.OneOf(*map(libcst.matchers.Name, owners)))
    return found | {
        (definer, user)
        for statement, user in index.statements()
        for node in libcst.matchers.findall(statement, owned)
        if (definer := definers.get(libcst.ensure_type(node, libcst.Attribute).attr.value, user)) != user
    }


class _PartIndex:
    """Which part of a body a node is in, by where the node is in the source."""

    __slots__ = ("_range_of", "_spans", "_starts", "_statements")

    def __init__(
        self,
        parts: Sequence[Unit | Section],
        range_of: Callable[[libcst.CSTNode], libcst.metadata.CodeRange],
    ) -> None:
        self._range_of = range_of

        self._statements = [
            (statement, index)
            for index, part in enumerate(parts)
            if isinstance(part, Unit)
            for statement in part.statements
        ]
        self._spans = sorted(
            (_span(range_of(_first_line_of(statement)))[0], _span(range_of(statement))[1], index)
            for statement, index in self._statements
        )
        self._starts = [start for start, _, _ in self._spans]

    def statements(self) -> Iterable[tuple[libcst.BaseStatement, int]]:
        """Each statement of a unit, with the index of its part."""
        return self._statements

    def part_of(self, node: libcst.CSTNode) -> int | None:
        """The index of the part the node is in, or `None` for a node outside the units of the body."""
        start, end = _span(self._range_of(node))
        position = bisect.bisect_right(self._starts, start) - 1
        if position < 0:  # pragma: no cover  # a name of a body is read in the body, after its first statement
            return None
        _, statement_end, index = self._spans[position]
        return index if end <= statement_end else None


def _accesses(
    scope: libcst.metadata.Scope,
    index: _PartIndex,
) -> Iterator[tuple[int, libcst.metadata.Access]]:
    """Each read of a name the body defines, with the part that defines it; a quoted annotation reads nothing."""
    for assignment in scope.assignments:
        definer = index.part_of(assignment.node) if isinstance(assignment, libcst.metadata.Assignment) else None
        if definer is not None:  # pragma: no branch  # each name of the scope is bound in a unit of the body
            yield from (
                (definer, access)
                for access in assignment.references
                if not isinstance(access.node, libcst.SimpleString)
            )


def _calls_own_function(statement: libcst.BaseStatement) -> bool:
    """Whether a class calls, in its body and not in a function of it, a function its body defines."""
    if not isinstance(statement, libcst.ClassDef) or not isinstance(statement.body, libcst.IndentedBlock):
        return False

    body = statement.body.body
    functions = {inner.name.value for inner in body if isinstance(inner, libcst.FunctionDef)}
    calls = (
        call
        for inner in body
        if not isinstance(inner, libcst.FunctionDef)
        for call in libcst.matchers.findall(inner, libcst.matchers.Call(func=libcst.matchers.Name()))
    )
    return any(
        isinstance(call, libcst.Call) and isinstance(call.func, libcst.Name) and call.func.value in functions
        for call in calls
    )


def _closure(definers: set[int], lazy: dict[int, set[int]]) -> set[int]:
    """The units needed through what each needed unit reads in its functions, which may be called at import."""
    needed: set[int] = set()
    pending = list(definers)
    while pending:
        definer = pending.pop()
        if definer not in needed:
            needed.add(definer)
            pending += lazy[definer]

    return needed


def _runs_at_import(access: libcst.metadata.Access, body: libcst.metadata.Scope) -> bool:
    """Whether a name is read as the body runs: in the body, or in a class or a comprehension inside it."""
    scope = access.scope
    while scope is not body and scope.parent is not scope:  # the scope of the built-ins is its own parent
        if isinstance(scope, libcst.metadata.FunctionScope):
            return False
        scope = scope.parent

    return True


def _counts_at_import(
    access: libcst.metadata.Access,
    annotation_of: Callable[[libcst.CSTNode], libcst.AnnAssign | libcst.FunctionDef | None],
    eager_annotations: bool,  # noqa: FBT001 - a fact of the module, passed on
    registers: Callable[[libcst.FunctionDef], bool],
) -> bool:
    match annotation_of(access.node):
        case libcst.AnnAssign():
            return eager_annotations or isinstance(access.scope, libcst.metadata.ClassScope)
        case libcst.FunctionDef() as function:
            return eager_annotations or registers(function)
        case _:  # pragma: no cover  # libcst reads an annotation of these alone
            return eager_annotations


def _span(code_range: libcst.metadata.CodeRange) -> tuple[tuple[int, int], tuple[int, int]]:
    return (code_range.start.line, code_range.start.column), (code_range.end.line, code_range.end.column)


def _first_line_of(statement: libcst.BaseStatement) -> libcst.CSTNode:
    """What a statement starts with: its first decorator, which libcst leaves out of the place of a definition."""
    match statement:
        case libcst.FunctionDef(decorators=[first, *_]) | libcst.ClassDef(decorators=[first, *_]):
            return first
        case _:
            return statement
