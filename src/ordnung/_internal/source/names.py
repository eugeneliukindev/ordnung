"""Which part of a body depends on which defined above it as the module is imported, and which reads which at all."""

from __future__ import annotations

import ast
import bisect
from collections import defaultdict
from typing import TYPE_CHECKING

from ordnung._internal.source.code_parts import CodePart
from ordnung._internal.source.scopes import Function, ScopeKind

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from ordnung._internal.source.code_parts import CodeSection
    from ordnung._internal.source.scopes import NameRead, Scope, Scopes


class PartsByLine:
    """Which part of a body holds a line, by the lines of its statements, the decorators of a definition among them."""

    __slots__ = ("_firsts", "_spans")

    def __init__(self, parts: Sequence[CodePart | CodeSection]) -> None:
        """Take the parts and sections a body was split into."""
        self._spans = sorted(
            (span.first, span.last, index)
            for index, part in enumerate(parts)
            if isinstance(part, CodePart)
            for span in part.spans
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


class PartReads:
    """What the parts of one body read of each other: what each depends on at import, reads at all, or would shadow.

    Each answer is a set of pairs of indices of the parts.
    """

    __slots__ = ("_by_line", "_eager_annotations", "_parts", "_reads", "_registers", "_scope", "_scopes")

    def __init__(
        self,
        parts: Sequence[CodePart | CodeSection],
        scope: Scope,
        scopes: Scopes,
        *,
        eager_annotations: bool,
        registers: Callable[[Function], bool],
    ) -> None:
        """Take the parts of a body, its scope, and when an annotation is read at import.

        An annotation is read at import when Python evaluates it as it defines what it annotates
        (`eager_annotations`), when it annotates a field of a class, which a library may read as the class is made, or
        when it annotates a function whose decorator may read it as it registers the function (`registers`).
        """
        self._parts = parts
        self._scope = scope
        self._scopes = scopes
        self._eager_annotations = eager_annotations
        self._registers = registers
        self._by_line = PartsByLine(parts)
        self._reads = self._name_reads()

    def dependencies(self) -> set[tuple[int, int]]:
        """Each part and a later one that depends on a name it defines at import.

        A part depends on a name at import when it is read in the body itself or in a class inside it, not in a function: there
        it is read only once the function is called. A function or a class read at import may be called: the names its
        functions read are its dependencies too, and so on.
        """
        eager: dict[int, set[int]] = defaultdict(set)
        lazy: dict[int, set[int]] = defaultdict(set)
        for definer, reader, read in self._reads:
            if self._at_import(read):
                eager[reader].add(definer)
            elif not _runs_at_import(read, self._scope):
                lazy[reader].add(definer)

        # a class that calls a function of its own body as it is made runs that function at import
        own_callers = [
            index for index, part in enumerate(self._parts) if isinstance(part, CodePart) and _calls_own_function(part)
        ]
        for caller in own_callers:
            eager[caller] |= lazy[caller]

        # a name defined below the one that reads it at import fails already: there is no order to keep
        return {
            (dependency, dependent)
            for dependent in eager
            for dependency in _closure(eager[dependent], lazy)
            if dependency < dependent
        }

    def shadows(self) -> set[tuple[int, int]]:
        """Each part and a later one that binds a name the first reads at import.

        The first reads the name as a scope around the body, or the built-ins, know it: moved below the binding, it would
        read the binding instead, as `@property` below a method named `property`.
        """
        found: set[tuple[int, int]] = set()
        for resolved in self._scopes.shadowed_in(self._scope):
            reader = self._by_line.holding(resolved.read.line)
            if reader is None or not self._at_import(resolved.read):
                continue
            binders = {self._by_line.holding(binding.line) for binding in resolved.bindings}
            found |= {(reader, binder) for binder in binders if binder is not None and binder > reader}
        return found

    def reads(self, receivers: frozenset[str]) -> set[tuple[int, int]]:
        """Each part and another that reads what it defines, at import or later.

        A part reads a name the body defines, or an attribute of one of `receivers`, such as `self.save` in a class.
        """
        found = {(definer, reader) for definer, reader, _ in self._reads}
        if not receivers:
            return found

        return found | self._attribute_reads(receivers)

    def _name_reads(self) -> list[tuple[int, int, NameRead]]:
        """Each read of a name the body defines by another part: the part that defines it, the one that reads it, the read."""
        found: list[tuple[int, int, NameRead]] = []
        for resolved in self._scopes.reads_of(self._scope):
            reader = self._by_line.holding(resolved.read.line)
            definers = {self._by_line.holding(binding.line) for binding in resolved.bindings}
            found += [
                (definer, reader, resolved.read)
                for definer in definers
                if definer is not None and reader is not None and reader != definer
            ]
        return found

    def _at_import(self, read: NameRead) -> bool:
        """Whether a name is read as the module is imported: as the body runs, and not in an annotation left unread."""
        if not _runs_at_import(read, self._scope):
            return False

        match read.annotation_of:
            case None:
                return True
            case ast.AnnAssign():
                return self._eager_annotations or read.scope.kind is ScopeKind.CLASS
            case function:
                return self._eager_annotations or self._registers(function)

    def _attribute_reads(self, receivers: frozenset[str]) -> set[tuple[int, int]]:
        """The pairs of a part and another that reads an attribute of `receivers` it defines, as `self.save`."""
        definers = {
            name: index
            for index, part in enumerate(self._parts)
            if isinstance(part, CodePart)
            for name in part.bound_names
        }

        found: set[tuple[int, int]] = set()
        for read in self._scopes.attribute_reads(*self._by_line.bounds):
            reader, definer = self._by_line.holding(read.line), definers.get(read.attribute)
            if read.receiver in receivers and reader is not None and definer is not None and definer != reader:
                found.add((definer, reader))
        return found


def _calls_own_function(code_part: CodePart) -> bool:
    """Whether a part is a class that calls, in its body and not in a function of it, a function its body defines."""
    match code_part.spans[0].statements:
        case [ast.ClassDef(body=body)]:
            functions = {inner.name for inner in body if isinstance(inner, Function)}
            calls = (node for inner in body if not isinstance(inner, Function) for node in ast.walk(inner))
            return any(
                isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions
                for call in calls
            )
        case _:
            return False


def _closure(definers: set[int], lazy: dict[int, set[int]]) -> set[int]:
    """The parts reached through what each reached part reads in its functions, which may be called at import."""
    reached: set[int] = set()
    pending = list(definers)
    while pending:
        definer = pending.pop()
        if definer not in reached:
            reached.add(definer)
            pending += lazy[definer]

    return reached


def _runs_at_import(read: NameRead, body: Scope) -> bool:
    """Whether a name is read as the body runs: in the body, or in a class or a comprehension inside it."""
    scope: Scope | None = read.scope
    while scope is not None and scope is not body:
        if scope.kind is ScopeKind.FUNCTION:
            return False
        scope = scope.parent

    return True
