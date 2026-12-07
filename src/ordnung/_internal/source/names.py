"""What a part of a body needs defined above it as the module is imported."""

from __future__ import annotations

import collections
import enum
from typing import TYPE_CHECKING

import libcst.matchers
import libcst.metadata

from ordnung._internal.source.code_parts import CodePart
from ordnung._internal.source.members import bound_names

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from ordnung._internal.source.code_parts import CodeSection
    from ordnung._internal.source.places import Places, Statements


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


def needs(
    parts: Sequence[CodePart | CodeSection],
    scope: libcst.metadata.Scope,
    *,
    places: Places,
    eager_annotations: bool,
    registers: Callable[[libcst.FunctionDef], bool],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a part and a later one that needs a name it defines at import.

    A name is needed at import when it is read in the body itself or in a class inside it, not in a function: there
    it is read only once the function is called. A function or a class read at import may be called: the names its
    functions read are needed then too, and so on. An annotation counts when Python evaluates it as it defines what
    it annotates (`eager_annotations`), when it annotates a field of a class, which a library may read as the class
    is made, or when it annotates a function whose decorator may read it as it registers the function (`registers`).
    """
    eager: dict[int, set[int]] = collections.defaultdict(set)
    lazy: dict[int, set[int]] = collections.defaultdict(set)
    for definer, user, access in _reads(scope, places.statements_of(parts)):
        if not _runs_at_import(access, scope):
            lazy[user].add(definer)
        elif not access.is_annotation or _counts_at_import(
            access, places, eager_annotations=eager_annotations, registers=registers
        ):
            eager[user].add(definer)

    # a class that calls a function of its own body as it is made runs that function at import
    own_callers = [
        index for index, part in enumerate(parts) if isinstance(part, CodePart) and _calls_own_function(part)
    ]
    for caller in own_callers:
        eager[caller] |= lazy[caller]

    # a name defined below the one that reads it at import fails already: there is no order to keep
    return {(needed, reader) for reader in eager for needed in _closure(eager[reader], lazy) if needed < reader}


def reads(
    parts: Sequence[CodePart | CodeSection],
    scope: libcst.metadata.Scope,
    *,
    places: Places,
    owners: frozenset[str],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a part and another that reads what it defines, at import or later.

    A part reads a name the body defines, or an attribute of one of `owners`, such as `self.save` in a class.
    """
    statements = places.statements_of(parts)
    found = {(definer, user) for definer, user, _ in _reads(scope, statements)}
    if not owners:
        return found

    definers = {name: definer for statement, definer in statements for name in bound_names(statement)}
    owned = libcst.matchers.Attribute(value=libcst.matchers.OneOf(*map(libcst.matchers.Name, owners)))
    return found | {
        (definer, user)
        for statement, user in statements
        for node in libcst.matchers.findall(statement, owned)
        if (definer := definers.get(libcst.ensure_type(node, libcst.Attribute).attr.value, user)) != user
    }


def _reads(
    scope: libcst.metadata.Scope,
    statements: Statements,
) -> Iterator[tuple[int, int, libcst.metadata.Access]]:
    """Each read of a name the body defines by another part: the part that defines it, the one that reads it, the read.

    A quoted annotation reads nothing.
    """
    for definer, access in _accesses(scope, statements):
        user = statements.unit_holding(access.node)
        if user is not None and user != definer:
            yield definer, user, access


def _accesses(
    scope: libcst.metadata.Scope,
    statements: Statements,
) -> Iterator[tuple[int, libcst.metadata.Access]]:
    """Each read of a name the body defines, with the part that defines it; a quoted annotation reads nothing."""
    for assignment in scope.assignments:
        definer = (
            statements.unit_holding(assignment.node) if isinstance(assignment, libcst.metadata.Assignment) else None
        )
        if definer is not None:  # pragma: no branch  # each name of the scope is bound in a part of the body
            yield from (
                (definer, access)
                for access in assignment.references
                if not isinstance(access.node, libcst.SimpleString)
            )


def _calls_own_function(code_part: CodePart) -> bool:
    """Whether a part is a class that calls, in its body and not in a function of it, a function its body defines."""
    statement = code_part.statements[0]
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
    """The parts needed through what each needed part reads in its functions, which may be called at import."""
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
    places: Places,
    *,
    eager_annotations: bool,
    registers: Callable[[libcst.FunctionDef], bool],
) -> bool:
    match places.annotation_holding(access.node):
        case libcst.AnnAssign():
            return eager_annotations or isinstance(access.scope, libcst.metadata.ClassScope)
        case libcst.FunctionDef() as function:
            return eager_annotations or registers(function)
        case _:  # pragma: no cover  # libcst reads an annotation of these alone
            return eager_annotations
