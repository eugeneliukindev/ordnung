"""Which part of a body needs which defined above it as the module is imported, and which reads which at all."""

from __future__ import annotations

import ast
import bisect
from collections import defaultdict
from typing import TYPE_CHECKING

from ordnung._internal.source.code_parts import CodePart
from ordnung._internal.source.scopes import ScopeKind

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from ordnung._internal.source.code_parts import CodeSection
    from ordnung._internal.source.scopes import Access, Scope, Scopes


class PartsByLine:
    """Which part of a body holds a line, by the lines of its statements, the decorators of a definition among them."""

    __slots__ = ("_firsts", "_spans")

    def __init__(self, parts: Sequence[CodePart | CodeSection]) -> None:
        """Take the parts and sections a body was cut into."""
        self._spans = sorted(
            (stretch.first, stretch.last, index)
            for index, part in enumerate(parts)
            if isinstance(part, CodePart)
            for stretch in part.stretches
        )
        self._firsts = [first for first, _, _ in self._spans]

    @property
    def bounds(self) -> tuple[int, int]:
        """The first line of the parts and the last."""
        return self._firsts[0], max(last for _, last, _ in self._spans)

    def holding(self, line: int) -> int | None:
        """The index of the part a line is in; `None` for a line out of the parts of the body."""
        position = bisect.bisect_right(self._firsts, line) - 1
        if position < 0:  # pragma: no cover  # a name of a body is read or bound in its parts, from the first on
            return None
        _, last, index = self._spans[position]
        return index if line <= last else None


def needs(
    parts: Sequence[CodePart | CodeSection],
    scope: Scope,
    scopes: Scopes,
    *,
    eager_annotations: bool,
    registers: Callable[[ast.FunctionDef | ast.AsyncFunctionDef], bool],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a part and a later one that needs a name it defines at import.

    A name is needed at import when it is read in the body itself or in a class inside it, not in a function: there
    it is read only once the function is called. A function or a class read at import may be called: the names its
    functions read are needed then too, and so on. An annotation counts when Python evaluates it as it defines what
    it annotates (`eager_annotations`), when it annotates a field of a class, which a library may read as the class
    is made, or when it annotates a function whose decorator may read it as it registers the function (`registers`).
    """
    eager: dict[int, set[int]] = defaultdict(set)
    lazy: dict[int, set[int]] = defaultdict(set)
    for definer, user, access in _reads(parts, scope, scopes):
        if not _runs_at_import(access, scope):
            lazy[user].add(definer)
        elif access.annotation_of is None or _counts_at_import(
            access, eager_annotations=eager_annotations, registers=registers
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


def shadows(
    parts: Sequence[CodePart | CodeSection],
    scope: Scope,
    scopes: Scopes,
    *,
    eager_annotations: bool,
    registers: Callable[[ast.FunctionDef | ast.AsyncFunctionDef], bool],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a part and a later one that binds a name the first reads at import.

    The first reads the name as a scope around the body, or the built-ins, know it: moved below the binding, it would
    read the binding instead, as `@property` below a method named `property`. Reads at import count as for `needs`.
    """
    by_line = PartsByLine(parts)
    found: set[tuple[int, int]] = set()
    for access, bindings in scopes.shadowed_in(scope):
        reader = by_line.holding(access.line)
        at_import = _runs_at_import(access, scope) and (
            access.annotation_of is None
            or _counts_at_import(access, eager_annotations=eager_annotations, registers=registers)
        )
        if reader is None or not at_import:
            continue
        binders = {by_line.holding(binding.line) for binding in bindings}
        found |= {(reader, binder) for binder in binders if binder is not None and binder > reader}
    return found


def reads(
    parts: Sequence[CodePart | CodeSection],
    scope: Scope,
    scopes: Scopes,
    *,
    receivers: frozenset[str],
) -> set[tuple[int, int]]:
    """The pairs of indices of `parts`, each a part and another that reads what it defines, at import or later.

    A part reads a name the body defines, or an attribute of one of `receivers`, such as `self.save` in a class.
    """
    found = {(definer, user) for definer, user, _ in _reads(parts, scope, scopes)}
    if not receivers:
        return found

    return found | _attribute_reads(parts, scopes, receivers=receivers)


def _reads(
    parts: Sequence[CodePart | CodeSection],
    scope: Scope,
    scopes: Scopes,
) -> list[tuple[int, int, Access]]:
    """Each read of a name the body defines by another part: the part that defines it, the one that reads it, the read."""
    by_line = PartsByLine(parts)
    found: list[tuple[int, int, Access]] = []
    for access, bindings in scopes.reads_of(scope):
        user = by_line.holding(access.line)
        definers = {by_line.holding(binding.line) for binding in bindings}
        found += [
            (definer, user, access)
            for definer in definers
            if definer is not None and user is not None and user != definer
        ]
    return found


def _calls_own_function(code_part: CodePart) -> bool:
    """Whether a part is a class that calls, in its body and not in a function of it, a function its body defines."""
    match code_part.stretches[0].written:
        case [ast.ClassDef(body=body)]:
            functions = {inner.name for inner in body if isinstance(inner, ast.FunctionDef | ast.AsyncFunctionDef)}
            calls = (
                node
                for inner in body
                if not isinstance(inner, ast.FunctionDef | ast.AsyncFunctionDef)
                for node in ast.walk(inner)
            )
            return any(
                isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions
                for call in calls
            )
        case _:
            return False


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


def _runs_at_import(access: Access, body: Scope) -> bool:
    """Whether a name is read as the body runs: in the body, or in a class or a comprehension inside it."""
    scope: Scope | None = access.scope
    while scope is not None and scope is not body:
        if scope.kind is ScopeKind.FUNCTION:
            return False
        scope = scope.parent

    return True


def _counts_at_import(
    access: Access,
    *,
    eager_annotations: bool,
    registers: Callable[[ast.FunctionDef | ast.AsyncFunctionDef], bool],
) -> bool:
    match access.annotation_of:
        case ast.AnnAssign():
            return eager_annotations or access.scope.kind is ScopeKind.CLASS
        case ast.FunctionDef() | ast.AsyncFunctionDef() as function:
            return eager_annotations or registers(function)
        case _:  # pragma: no cover  # an access out of an annotation is not asked about
            return eager_annotations


def _attribute_reads(
    parts: Sequence[CodePart | CodeSection],
    scopes: Scopes,
    *,
    receivers: frozenset[str],
) -> set[tuple[int, int]]:
    """The pairs of a part and another that reads an attribute of `receivers` it defines, as `self.save`."""
    definers = {
        name: index for index, part in enumerate(parts) if isinstance(part, CodePart) for name in part.bound_names
    }
    by_line = PartsByLine(parts)

    found: set[tuple[int, int]] = set()
    for read in scopes.attribute_reads(*by_line.bounds):
        user, definer = by_line.holding(read.line), definers.get(read.attribute)
        if read.receiver in receivers and user is not None and definer is not None and definer != user:
            found.add((definer, user))
    return found
