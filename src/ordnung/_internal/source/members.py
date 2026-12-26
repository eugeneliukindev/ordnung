"""What a member of Python is made of, read once from the statements `ast` parsed."""

from __future__ import annotations

import ast
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from ordnung._internal.domain.body import Owner
from ordnung._internal.domain.member import Member, Statement
from ordnung._internal.source.annotations import Declarations, read_annotation
from ordnung._internal.source.scopes import dotted_name

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

# the statements of one span of lines: one statement, or the simple statements of a line, as `a = 1; b = 2`
type Statements = tuple[ast.stmt, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class MemberReader:
    """Reads the members of one body."""

    # of a node read on a line, in the scope of the body
    qualified_names: Callable[[ast.expr, int], Sequence[str]]
    member_names: frozenset[str]
    declarations: Declarations
    postponed: bool = False

    def owner_of(self, node: ast.ClassDef, name: str) -> Owner:
        """Keep class-only options with the body they affect."""
        member = self.member_of((node,))
        flags = tuple(
            (decorator, option.arg, option.value.value)
            for decorator, expression in zip(member.decorators, node.decorator_list, strict=True)
            if isinstance(expression, ast.Call)
            for option in expression.keywords
            if option.arg and isinstance(option.value, ast.Constant) and isinstance(option.value.value, bool)
        )

        return Owner(
            name=name, line=node.lineno, member=member, ignored_names=_ignored_names(node), decorator_flags=flags
        )

    def member_of(self, statements: Statements) -> Member:
        """The member the statements of a part start with, which names it."""
        statement = statement_of(statements)
        match statements:
            case [ast.FunctionDef() | ast.AsyncFunctionDef() as function]:
                return Member(
                    statement=statement,
                    name=function.name,
                    decorators=tuple(map(self._full_name, function.decorator_list)),
                    is_async=isinstance(function, ast.AsyncFunctionDef),
                )
            case [ast.ClassDef() as class_]:
                metaclasses = [keyword.value for keyword in class_.keywords if keyword.arg == "metaclass"]
                bases = self._full_names(class_.bases)
                return Member(
                    statement=statement,
                    name=class_.name,
                    decorators=tuple(map(self._full_name, class_.decorator_list)),
                    bases=bases,
                    ancestors=frozenset[str]().union(*(self.declarations.bases.get(base, ()) for base in bases)),
                    metaclass="".join(self._full_names(metaclasses)),
                )
            case [ast.Assign(targets=targets, value=value)]:
                bound = [target.id for target in targets if isinstance(target, ast.Name)]
                return self._assignment(statement, bound[0] if bound else "", value)
            case [ast.AnnAssign(target=target, annotation=annotation, value=value)]:
                name = target.id if isinstance(target, ast.Name) else ""
                return replace(
                    self._assignment(statement, name, value),
                    annotation=read_annotation(annotation, self._resolve_annotation, postponed=self.postponed),
                )
            case _:
                return Member(statement=statement, name=_name_of(statements))

    def _assignment(self, statement: Statement, name: str, value: ast.expr | None) -> Member:
        refers = isinstance(value, ast.Name) and value.id in self.member_names and value.id != name
        nodes = [] if value is None else list(ast.walk(value))
        arguments = (argument for call in nodes if isinstance(call, ast.Call) for argument in _arguments_of(call))
        return Member(
            statement=statement,
            name=name,
            value="" if value is None else self._full_name(value),
            has_default=value is not None,
            refers_to_member=refers,
            calls=any(isinstance(node, ast.Call) for node in nodes),
            passes_module_name=any(
                isinstance(argument, ast.Name) and argument.id == "__name__" for argument in arguments
            ),
        )

    def _full_names(self, nodes: Iterable[ast.expr]) -> frozenset[str]:
        return frozenset(self._full_name(node) for node in nodes)

    def _resolve_annotation(self, node: ast.expr, line: int) -> str:
        names = self.qualified_names(node, line)
        if len(names) == 1:
            return self.declarations.aliases.get(names[0], names[0]).removeprefix("builtins.")
        return dotted_name(node) or ""

    def _full_name(self, node: ast.expr) -> str:
        """The full name of what a node names, calls or subscripts; the name as written when no import tells it."""
        resolved = sorted(self.qualified_names(node, node.lineno))
        dotted = dotted_name(node) or ""
        return (resolved[0] if resolved else dotted).removeprefix("builtins.")


def statement_of(statements: Statements) -> Statement:  # noqa: PLR0911, WPS212 - a return for each kind
    """The kind of the statements of a part, by their syntax alone."""
    match statements:
        case [ast.FunctionDef() | ast.AsyncFunctionDef()]:
            return Statement.FUNCTION
        case [ast.ClassDef()]:
            return Statement.CLASS
        case [ast.If(test=ast.Name(id="TYPE_CHECKING") | ast.Attribute(attr="TYPE_CHECKING"))]:
            return Statement.TYPE_CHECKING_BLOCK
        case [
            ast.If(
                test=ast.Compare(left=ast.Name(id="__name__"), ops=[ast.Eq()], comparators=[ast.Constant("__main__")])
            )
        ]:
            return Statement.MAIN
        case [ast.If() | ast.Try() as block] if _holds_only_imports(block):
            return Statement.IMPORT
        case [simple]:
            return _simple_statement_of(simple)
        case _:
            return Statement.OTHER


def bound_names(statements: Statements) -> set[str]:
    """The names statements bind by a definition or an assignment; imports are left to the import sorters."""
    match statements:
        case [ast.FunctionDef(name=name) | ast.AsyncFunctionDef(name=name) | ast.ClassDef(name=name)]:
            return {name}
        case [ast.Assign(targets=targets)]:
            return {target.id for target in targets if isinstance(target, ast.Name)}
        case [ast.AnnAssign(target=ast.Name(id=name))] | [ast.TypeAlias(name=ast.Name(id=name))]:
            return {name}
        case _:
            return set()


def _simple_statement_of(simple: ast.stmt) -> Statement:  # noqa: WPS212 - a return for each kind
    match simple:
        case ast.Import() | ast.ImportFrom():
            return Statement.IMPORT
        # an assignment to an attribute, an item or several names changes what is there: it stays where it is
        case ast.Assign(targets=targets) if all(isinstance(target, ast.Name) for target in targets):
            return Statement.ASSIGNMENT
        case ast.AnnAssign(target=ast.Name()):
            return Statement.ANNOTATION
        case ast.TypeAlias():
            return Statement.TYPE_ALIAS
        case ast.Expr(value=ast.Constant(value=str() | bytes())):
            return Statement.DOCSTRING
        case _:
            return Statement.OTHER


def _name_of(statements: Statements) -> str:
    """The name of a type alias or an import: what it binds, or the module it imports from."""
    match statements:
        case [ast.TypeAlias(name=ast.Name(id=name))]:
            return name
        case [ast.ImportFrom(module=str() as module)]:
            return module
        case [ast.Import(names=[first, *_])]:
            return first.name
        case _:
            return ""


def _arguments_of(call: ast.Call) -> Iterator[ast.expr]:
    yield from call.args
    yield from (keyword.value for keyword in call.keywords)


def _holds_only_imports(block: ast.If | ast.Try) -> bool:
    """An `if` or a `try` of imports alone, such as an import of a backport, with a fallback assignment at most.

    A `raise` counts too: an import of an extra that fails with an error of its own is an import all the same.
    """
    simples = list(_simple_statements(block))
    allowed = ast.Import | ast.ImportFrom | ast.Pass | ast.Assign | ast.Raise
    return all(isinstance(simple, allowed) for simple in simples) and any(
        isinstance(simple, ast.Import | ast.ImportFrom) for simple in simples
    )


def _simple_statements(statement: ast.stmt) -> Iterator[ast.stmt]:
    """The simple statements of a statement and of the blocks inside an `if` or a `try`; another one as it is."""
    match statement:
        case ast.If(body=body, orelse=orelse):
            blocks = [body, orelse]
        case ast.Try(body=body, handlers=handlers, orelse=orelse, finalbody=finalbody):
            blocks = [body, *(except_handler.body for except_handler in handlers), orelse, finalbody]
        case _:
            blocks = []
            yield statement
    for block in blocks:
        for inner in block:
            yield from _simple_statements(inner)


def _ignored_names(owner: ast.ClassDef) -> frozenset[str]:
    """Read literal _ignore_ declarations without evaluating the class body."""
    for node in owner.body:
        match node:
            case ast.Assign(targets=[ast.Name(id="_ignore_")], value=value):
                return _literal_names(value)
            case ast.AnnAssign(target=ast.Name(id="_ignore_"), value=value):
                return _literal_names(value)
            case _:
                pass
    return frozenset()


def _literal_names(value: ast.expr | None) -> frozenset[str]:
    match value:
        case ast.Constant(value=str(names)):
            return frozenset(names.replace(",", " ").split())
        case ast.List(elts=elements) | ast.Tuple(elts=elements) | ast.Set(elts=elements):
            return frozenset(
                element.value
                for element in elements
                if isinstance(element, ast.Constant) and isinstance(element.value, str)
            )
        case _:
            return frozenset()
