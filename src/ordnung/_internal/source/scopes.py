"""The scopes of a module, the names each binds, and each read of a name: what Python would resolve, read by `ast`."""

from __future__ import annotations

import ast
import bisect
import builtins
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

# what an annotation annotates
type AnnotatedNode = ast.AnnAssign | Function

_BUILTINS = frozenset(builtins.__dict__)

# a definition, which binds its name and makes a scope
Function = ast.FunctionDef | ast.AsyncFunctionDef
Definition = ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef


class ScopeKind(Enum):
    """What makes a scope."""

    MODULE = auto()
    CLASS = auto()
    # a function, a lambda, or the lazy value of a `type` alias
    FUNCTION = auto()
    COMPREHENSION = auto()


@dataclass(frozen=True, slots=True)
class Binding:
    """A name bound in a scope: the line of what binds it, the line it is bound after, and the full name of an import."""

    line: int
    # the last line of a `def` or a `class`, which binds its name once it is made; else `line`
    bound_after: int
    # `os.path` of `import os.path as p`; `None` for a name the module defines
    imported: str | None = None


@dataclass(eq=False, slots=True)
class Scope:
    """A scope: what makes it, the one around it, its qualified name, and the names it binds."""

    kind: ScopeKind
    parent: Scope | None
    # what the qualified names of its names start with: `A.` in class `A`, `f.<locals>.` in `f`
    prefix: str
    bindings: defaultdict[str, list[Binding]] = field(default_factory=lambda: defaultdict(list))
    global_names: set[str] = field(default_factory=set[str])
    nonlocal_names: set[str] = field(default_factory=set[str])

    def bind(self, name: str, line: int, *, bound_after: int | None = None, imported: str | None = None) -> None:
        """Note a name this scope binds."""
        self.bindings[name].append(Binding(line, bound_after or line, imported))

    def bindings_seen(self, name: str, *, read_in: Scope, line: int) -> list[Binding]:
        """The bindings of a name in this scope that a read of it in `read_in`, on a line, sees.

        A class scope is seen from its own body alone, not from the functions and comprehensions inside it. Read in
        the body of the module or of a class that binds it, a name sees the bindings made above it alone; read in a
        function, it sees them all, as the function runs later.
        """
        if (self is not read_in and self.kind is ScopeKind.CLASS) or name in self.nonlocal_names:
            return []
        bindings = self.bindings.get(name, [])
        if self is read_in and self.kind in {ScopeKind.MODULE, ScopeKind.CLASS}:
            return [binding for binding in bindings if binding.bound_after < line]
        return bindings


@dataclass(frozen=True, slots=True)
class NameRead:
    """A read of a name: where it is, the scope it is read in, and what the annotation it is in annotates."""

    name: str
    line: int
    scope: Scope
    # `None` out of an annotation
    annotation_of: AnnotatedNode | None


@dataclass(frozen=True, slots=True)
class Resolved:
    """A read of a name, and the bindings it refers to."""

    read: NameRead
    bindings: list[Binding]


@dataclass(frozen=True, slots=True)
class AttributeRead:
    """An attribute of a name, read or set, as `save` of `self.save`: the name, the attribute and the line."""

    receiver: str
    attribute: str
    line: int


class Scopes:
    """The scopes of a module, the scope of the body of each class, every read of a name and of an attribute of one."""

    __slots__ = ("_attribute_lines", "_attribute_reads", "_resolved", "_shadowed", "module", "name_reads", "of_class")

    def __init__(self, module: ast.Module) -> None:
        """Read the scopes of a module, each name it binds and each read of a name."""
        visitor = _Visitor()
        visitor.visit(module)
        self.module = visitor.module
        self.of_class = visitor.of_class
        self.name_reads = visitor.name_reads
        self._attribute_reads = sorted(visitor.attribute_reads, key=lambda read: read.line)
        self._attribute_lines = [read.line for read in self._attribute_reads]
        self._resolved: dict[Scope, list[Resolved]] = {}
        self._shadowed: dict[Scope, list[Resolved]] = {}
        for read in self.name_reads:
            scope, bindings = self.resolve(read.name, read.scope, line=read.line)
            if scope is not None:
                self._resolved.setdefault(scope, []).append(Resolved(read, bindings))
            # each scope the read passes on its way binds the name below it, if at all: there it would mean that binding
            passed: Scope | None = read.scope
            while passed is not None and passed is not scope:
                later = passed.bindings_seen(read.name, read_in=read.scope, line=sys.maxsize)
                if later:
                    self._shadowed.setdefault(passed, []).append(Resolved(read, later))
                passed = passed.parent

    def reads_of(self, scope: Scope) -> list[Resolved]:
        """Each read of a name that resolves to bindings of a scope, with those bindings."""
        return self._resolved.get(scope, [])

    def attribute_reads(self, first: int, last: int) -> list[AttributeRead]:
        """The reads of an attribute of a name on the lines from `first` to `last`."""
        start = bisect.bisect_left(self._attribute_lines, first)
        end = bisect.bisect_right(self._attribute_lines, last)
        return self._attribute_reads[start:end]

    def shadowed_in(self, scope: Scope) -> list[Resolved]:
        """Each read of a name that resolves past a scope which binds the name below the read, with those bindings."""
        return self._shadowed.get(scope, [])

    def resolve(self, name: str, scope: Scope, *, line: int) -> tuple[Scope | None, list[Binding]]:
        """The scope a name read in a scope on a line resolves to, as Python resolves it, and the bindings it refers to.

        The nearest scope whose bindings the read sees wins, as `Scope.bindings_seen` tells them; `global` sends the
        read to the module. A built-in or an unknown name resolves to no scope.
        """
        current: Scope | None = scope
        while current is not None:
            if name in current.global_names:
                current = self.module
            bindings = current.bindings_seen(name, read_in=scope, line=line)
            if bindings:
                return current, bindings
            current = current.parent
        return None, []

    def qualified_names(self, node: ast.expr, scope: Scope, *, line: int) -> list[str]:
        """The full names of what a node names, calls or subscripts, none for a name that cannot be told.

        An imported name goes by its import, a name of the module by itself, a name of a class by the class as well,
        and a built-in by `builtins`.
        """
        dotted = dotted_name(node)
        if dotted is None:
            return []
        head, _, rest = dotted.partition(".")
        tail = f".{rest}" if rest else ""

        found, bindings = self.resolve(head, scope, line=line)
        if found is None:
            return [f"builtins.{dotted}"] if head in _BUILTINS else []
        own = f"{found.prefix}{dotted}"
        return sorted(own if binding.imported is None else f"{binding.imported}{tail}" for binding in bindings)


def dotted_name(node: ast.expr) -> str | None:
    """The dotted name a node stands for: `a.b.c`, or that of what a call calls or a subscript subscripts."""
    match node:
        case ast.Name(id=name):
            return name
        case ast.Attribute(value=value, attr=attribute):
            head = dotted_name(value)
            return None if head is None else f"{head}.{attribute}"
        case ast.Call(func=inner) | ast.Subscript(value=inner) | ast.Starred(value=inner):
            return dotted_name(inner)
        # read as the names they are written as
        case ast.Constant(value=None | True | False as constant):
            return str(constant)
        case _:
            return None


class _Visitor(ast.NodeVisitor):  # noqa: WPS214 - a hook for each node that binds a name or makes a scope
    """Walks a module once: the scopes it makes, the names each binds, and each name read."""

    def __init__(self) -> None:
        self.module = Scope(ScopeKind.MODULE, None, "")
        self.of_class: dict[ast.ClassDef, Scope] = {}
        self.name_reads: list[NameRead] = []
        self.attribute_reads: list[AttributeRead] = []
        self._scope: Scope = self.module
        self._annotation_of: AnnotatedNode | None = None

    @override
    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Store):
            self._scope.bind(node.id, node.lineno)
        else:
            self.name_reads.append(NameRead(node.id, node.lineno, self._scope, self._annotation_of))

    @override
    def visit_Attribute(self, node: ast.Attribute) -> None:
        if isinstance(node.value, ast.Name):
            self.attribute_reads.append(AttributeRead(node.value.id, node.attr, node.lineno))
        self.generic_visit(node)

    @override
    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._function(node)

    @override
    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._function(node)

    @override
    def visit_Lambda(self, node: ast.Lambda) -> None:
        self._visit_all(node.args.defaults, node.args.kw_defaults)
        self._enter(ScopeKind.FUNCTION, "<lambda>.<locals>.")
        self._bind_arguments(node.args)
        self.visit(node.body)
        self._leave()

    @override
    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._scope.bind(node.name, node.lineno, bound_after=node.end_lineno)
        self._type_parameters(node.type_params)
        self._visit_all(node.decorator_list, node.bases, node.keywords)
        scope = self._enter(ScopeKind.CLASS, f"{node.name}.")
        self.of_class[node] = scope
        self._visit_all(node.body)
        self._leave()

    @override
    def visit_AnnAssign(self, node: ast.AnnAssign) -> None:
        self._annotated(node.annotation, node)
        if node.value is not None:
            self.visit(node.value)
        self.visit(node.target)

    @override
    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.asname is None:
                head = alias.name.partition(".")[0]
                self._scope.bind(head, node.lineno, imported=head)
            else:
                self._scope.bind(alias.asname, node.lineno, imported=alias.name)

    @override
    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        module = "." * node.level + (node.module or "")
        for alias in node.names:
            if alias.name == "*":
                continue
            full = f"{module}{alias.name}" if module.endswith(".") or not module else f"{module}.{alias.name}"
            self._scope.bind(alias.asname or alias.name, node.lineno, imported=full)

    @override
    def visit_Global(self, node: ast.Global) -> None:
        self._scope.global_names.update(node.names)

    @override
    def visit_Nonlocal(self, node: ast.Nonlocal) -> None:
        self._scope.nonlocal_names.update(node.names)

    @override
    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if node.name is not None:
            self._scope.bind(node.name, node.lineno)
        self.generic_visit(node)

    @override
    def visit_NamedExpr(self, node: ast.NamedExpr) -> None:
        self.visit(node.value)
        target: Scope = self._scope
        while target.kind is ScopeKind.COMPREHENSION and target.parent is not None:
            target = target.parent
        target.bind(node.target.id, node.target.lineno)

    @override
    def visit_MatchAs(self, node: ast.MatchAs) -> None:
        if node.name is not None:
            self._scope.bind(node.name, node.lineno)
        self.generic_visit(node)

    @override
    def visit_MatchStar(self, node: ast.MatchStar) -> None:
        if node.name is not None:
            self._scope.bind(node.name, node.lineno)

    @override
    def visit_MatchMapping(self, node: ast.MatchMapping) -> None:
        if node.rest is not None:
            self._scope.bind(node.rest, node.lineno)
        self.generic_visit(node)

    @override
    def visit_TypeAlias(self, node: ast.TypeAlias) -> None:
        self.visit(node.name)
        self._enter(ScopeKind.FUNCTION, "")
        self._visit_all(node.type_params)
        self.visit(node.value)
        self._leave()

    @override
    def visit_ListComp(self, node: ast.ListComp) -> None:
        self._comprehension(node.generators, node.elt)

    @override
    def visit_SetComp(self, node: ast.SetComp) -> None:
        self._comprehension(node.generators, node.elt)

    @override
    def visit_GeneratorExp(self, node: ast.GeneratorExp) -> None:
        self._comprehension(node.generators, node.elt)

    @override
    def visit_DictComp(self, node: ast.DictComp) -> None:
        self._comprehension(node.generators, node.key, node.value)

    @override
    def visit_TypeVar(self, node: ast.TypeVar) -> None:
        self._scope.bind(node.name, node.lineno)
        self.generic_visit(node)

    @override
    def visit_ParamSpec(self, node: ast.ParamSpec) -> None:
        self._scope.bind(node.name, node.lineno)
        self.generic_visit(node)

    @override
    def visit_TypeVarTuple(self, node: ast.TypeVarTuple) -> None:
        self._scope.bind(node.name, node.lineno)
        self.generic_visit(node)

    def _function(self, node: Function) -> None:
        self._scope.bind(node.name, node.lineno, bound_after=node.end_lineno)
        self._type_parameters(node.type_params)
        self._visit_all(node.decorator_list, node.args.defaults, node.args.kw_defaults)
        for argument in _arguments(node.args):
            if argument.annotation is not None:
                self._annotated(argument.annotation, node)
        if node.returns is not None:
            self._annotated(node.returns, node)

        self._enter(ScopeKind.FUNCTION, f"{node.name}.<locals>.")
        self._bind_arguments(node.args)
        self._visit_all(node.body)
        self._leave()

    def _type_parameters(self, type_params: list[ast.type_param]) -> None:
        """The bounds and defaults of the type parameters of a definition, which Python evaluates lazily."""
        if type_params:
            self._enter(ScopeKind.FUNCTION, "")
            self._visit_all(type_params)
            self._leave()

    def _comprehension(self, generators: list[ast.comprehension], *produced: ast.expr | None) -> None:
        first = generators[0]
        # the first iterable runs in the scope around
        self.visit(first.iter)
        self._enter(ScopeKind.COMPREHENSION, "")
        self.visit(first.target)
        self._visit_all(first.ifs)
        for generator in generators[1:]:
            self._visit_all((generator.iter, generator.target), generator.ifs)
        self._visit_all(produced)
        self._leave()

    def _annotated(self, annotation: ast.expr, owner: AnnotatedNode) -> None:
        around = self._annotation_of
        self._annotation_of = owner
        self.visit(annotation)
        self._annotation_of = around

    def _bind_arguments(self, arguments: ast.arguments) -> None:
        for argument in _arguments(arguments):
            self._scope.bind(argument.arg, argument.lineno)

    def _visit_all(self, *groups: Iterable[ast.AST | None]) -> None:
        for group in groups:
            for node in group:
                if node is not None:
                    self.visit(node)

    def _enter(self, kind: ScopeKind, name: str) -> Scope:
        """Go into a new scope inside the current one; `name` is what its names are qualified by after that of the scope."""
        prefix = self._scope.prefix
        self._scope = Scope(kind, self._scope, f"{prefix}{name}")
        return self._scope

    def _leave(self) -> None:
        if self._scope.parent is None:  # pragma: no cover  # each scope left was entered
            raise AssertionError(self._scope)
        self._scope = self._scope.parent


def _arguments(arguments: ast.arguments) -> Iterator[ast.arg]:
    yield from (*arguments.posonlyargs, *arguments.args, *arguments.kwonlyargs)
    yield from (argument for argument in (arguments.vararg, arguments.kwarg) if argument is not None)
