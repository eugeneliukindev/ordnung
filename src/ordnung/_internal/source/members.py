"""What a member of Python is made of, read once from the statements `ast` parsed."""

from __future__ import annotations

import ast
import dataclasses
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Member, Statement
from ordnung._internal.source.scopes import dotted_name

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Sequence

# the statements of one stretch of lines: one statement, or the simple statements of a line, as `a = 1; b = 2`
type Written = tuple[ast.stmt, ...]


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class MemberReader:
    """Reads the members of one body."""

    qualified_names: Callable[[ast.expr, int], Sequence[str]]  # of a node read on a line, in the scope of the body
    member_names: frozenset[str]  # the names the body defines
    assignments_are_fields: bool

    def read(self, written: Written) -> Member:
        """The member the statements of a part start with, which names it."""
        statement = statement_of(written)
        match written:
            case [ast.FunctionDef() | ast.AsyncFunctionDef() as function]:
                return Member(
                    statement=statement,
                    name=function.name,
                    decorators=self._full_names(function.decorator_list),
                    is_async=isinstance(function, ast.AsyncFunctionDef),
                )
            case [ast.ClassDef() as class_]:
                metaclasses = [keyword.value for keyword in class_.keywords if keyword.arg == "metaclass"]
                return Member(
                    statement=statement,
                    name=class_.name,
                    decorators=self._full_names(class_.decorator_list),
                    bases=self._full_names(class_.bases),
                    metaclass="".join(self._full_names(metaclasses)),
                )
            case [ast.Assign(targets=targets, value=value)]:
                bound = [target.id for target in targets if isinstance(target, ast.Name)]
                return self._assignment(statement, bound[0] if bound else "", value)
            case [ast.AnnAssign(target=target, annotation=annotation, value=value)]:
                name = target.id if isinstance(target, ast.Name) else ""
                return dataclasses.replace(
                    self._assignment(statement, name, value), annotation=self._annotation(annotation)
                )
            case _:
                return Member(statement=statement, name=_name_of(written))

    def _assignment(self, statement: Statement, name: str, value: ast.expr | None) -> Member:
        refers = isinstance(value, ast.Name) and value.id in self.member_names and value.id != name
        nodes = [] if value is None else list(ast.walk(value))
        arguments = (argument for call in nodes if isinstance(call, ast.Call) for argument in _arguments_of(call))
        return Member(
            statement=statement,
            name=name,
            value="" if value is None else self._full_name(value),
            refers_to_member=refers,
            calls=any(isinstance(node, ast.Call) for node in nodes),
            passes_module_name=any(
                isinstance(argument, ast.Name) and argument.id == "__name__" for argument in arguments
            ),
            assignments_are_fields=self.assignments_are_fields,
        )

    def _full_names(self, nodes: Iterable[ast.expr]) -> frozenset[str]:
        return frozenset(self._full_name(node) for node in nodes)

    def _annotation(self, annotation: ast.expr) -> str:
        """The full name of an annotation; a quoted one, as `"ClassVar[int]"`, goes by the expression it holds."""
        if not (isinstance(annotation, ast.Constant) and isinstance(annotation.value, str)):
            return self._full_name(annotation)
        try:
            held = ast.parse(annotation.value.strip(), mode="eval").body
        except SyntaxError:
            return ""
        return self._full_name(held, line=annotation.lineno)

    def _full_name(self, node: ast.expr, *, line: int | None = None) -> str:
        """The full name of what a node names, calls or subscripts; the name as written when no import tells it."""
        resolved = sorted(self.qualified_names(node, line or node.lineno))
        written = dotted_name(node) or ""
        return (resolved[0] if resolved else written).removeprefix("builtins.")


def statement_of(written: Written) -> Statement:  # noqa: PLR0911, WPS212 - a return for each kind
    """The kind of the statements of a part, by their syntax alone."""
    match written:
        case [ast.FunctionDef() | ast.AsyncFunctionDef()]:
            return Statement.FUNCTION
        case [ast.ClassDef()]:
            return Statement.CLASS
        case [ast.If(test=test)] if _is_type_checking(test):
            return Statement.TYPE_CHECKING_BLOCK
        case [ast.If(test=test)] if _is_main(test):
            return Statement.MAIN
        case [ast.If() | ast.Try() as block] if _holds_only_imports(block):
            return Statement.IMPORT
        case [simple]:
            return _simple_statement_of(simple)
        case _:
            return Statement.OTHER


def bound_names(written: Written) -> set[str]:
    """The names statements bind by a definition or an assignment; imports are left to the import sorters."""
    match written:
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


def _name_of(written: Written) -> str:
    """The name of a type alias or an import: what it binds, or the module it imports from."""
    match written:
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


def _is_type_checking(test: ast.expr) -> bool:
    match test:
        case ast.Name(id="TYPE_CHECKING") | ast.Attribute(attr="TYPE_CHECKING"):
            return True
        case _:
            return False


def _is_main(test: ast.expr) -> bool:
    match test:
        case ast.Compare(left=ast.Name(id="__name__"), ops=[ast.Eq()], comparators=[ast.Constant(value="__main__")]):
            return True
        case _:
            return False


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
