"""What a member of Python is made of, read once from the tree of libcst."""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING

import libcst.helpers  # noqa: WPS301 - it names libcst too
import libcst.matchers  # noqa: WPS301 - a submodule of libcst, named in full

from ordnung._internal.domain.member import Member, Statement

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Iterable, Iterator

    from libcst.metadata import QualifiedName


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class MemberReader:
    """Reads the member of the members of one body."""

    qualified_names: Callable[[libcst.CSTNode], Collection[QualifiedName]]  # as the scope of a node tells them
    member_names: frozenset[str]  # the names the body defines
    assignments_are_fields: bool

    def read(self, statement: libcst.BaseStatement) -> Member:  # noqa: PLR0911, WPS210, WPS212 - a return for each kind
        """The member of the first statement of a unit, which names it."""
        statement_kind = statement_of(statement)

        match statement:  # noqa: WPS242 - a case for each kind of member
            case libcst.FunctionDef(name=name, decorators=decorators, asynchronous=asynchronous):
                return Member(
                    statement=statement_kind,
                    name=name.value,
                    decorators=self._full_names(decorator.decorator for decorator in decorators),
                    is_async=asynchronous is not None,
                )
            case libcst.ClassDef(name=name, decorators=decorators, bases=bases, keywords=keywords):
                metaclasses = [keyword.value for keyword in keywords if _keyword(keyword) == "metaclass"]
                return Member(
                    statement=statement_kind,
                    name=name.value,
                    decorators=self._full_names(decorator.decorator for decorator in decorators),
                    bases=self._full_names(base.value for base in bases),
                    metaclass="".join(self._full_names(metaclasses)),
                )
            case libcst.SimpleStatementLine(body=[libcst.Assign(targets=targets, value=assigned)]):
                bound = [target.target.value for target in targets if isinstance(target.target, libcst.Name)]
                return self._assignment(statement_kind, bound[0] if bound else "", assigned)
            case libcst.SimpleStatementLine(
                body=[libcst.AnnAssign(target=target, annotation=annotation, value=assigned)],
            ):
                member = self._assignment(
                    statement_kind, target.value if isinstance(target, libcst.Name) else "", assigned
                )
                return dataclasses.replace(member, annotation=self._full_name(annotation.annotation))
            case libcst.SimpleStatementLine(body=[libcst.TypeAlias(name=name)]):
                return Member(statement=statement_kind, name=name.value)
            case libcst.SimpleStatementLine(
                body=[libcst.ImportFrom(module=libcst.Attribute() | libcst.Name() as module)]
            ):
                return Member(statement=statement_kind, name=libcst.helpers.get_full_name_for_node_or_raise(module))
            case libcst.SimpleStatementLine(body=[libcst.Import(names=[first, *_])]):
                return Member(statement=statement_kind, name=libcst.helpers.get_full_name_for_node_or_raise(first.name))
            case _:
                return Member(statement=statement_kind)

    def _assignment(self, statement_kind: Statement, name: str, assigned: libcst.BaseExpression | None) -> Member:
        refers = isinstance(assigned, libcst.Name) and assigned.value in self.member_names and assigned.value != name
        return Member(
            statement=statement_kind,
            name=name,
            value="" if assigned is None else self._full_name(assigned),
            refers_to_member=refers,
            calls=assigned is not None and bool(libcst.matchers.findall(assigned, libcst.matchers.Call())),
            passes_module_name=assigned is not None
            and bool(libcst.matchers.findall(assigned, libcst.matchers.Arg(value=libcst.matchers.Name("__name__")))),
            assignments_are_fields=self.assignments_are_fields,
        )

    def _full_names(self, nodes: Iterable[libcst.BaseExpression]) -> frozenset[str]:
        return frozenset(self._full_name(node) for node in nodes)

    def _full_name(self, node: libcst.BaseExpression) -> str:
        """The full name of what a node names, calls or subscripts; the name as written when no import tells it."""
        match node:
            case libcst.Call(func=inner) | libcst.Subscript(value=inner):
                head = inner
            case _:
                head = node

        resolved = sorted(name.name for name in self.qualified_names(head))
        written = libcst.helpers.get_full_name_for_node(head) or ""
        return (resolved[0] if resolved else written).removeprefix("builtins.")


def statement_of(statement: libcst.BaseStatement) -> Statement:  # noqa: PLR0911, WPS212 - a return for each kind
    """The kind of a statement, by its syntax alone."""
    match statement:
        case libcst.FunctionDef():
            return Statement.FUNCTION
        case libcst.ClassDef():
            return Statement.CLASS
        case libcst.SimpleStatementLine(body=[small]):
            return _small_statement_of(small)
        case libcst.If(test=test) if _is_type_checking(test):
            return Statement.TYPE_CHECKING_BLOCK
        case libcst.If(test=test) if _is_main(test):
            return Statement.MAIN
        case libcst.If() | libcst.Try() if _holds_only_imports(statement):
            return Statement.IMPORT
        case _:
            return Statement.OTHER


def bound_names(statement: libcst.BaseStatement) -> set[str]:
    """The names a statement binds by a definition or an assignment; imports are left to the import sorters."""
    match statement:
        case libcst.FunctionDef(name=name) | libcst.ClassDef(name=name):
            return {name.value}
        case libcst.SimpleStatementLine(body=[libcst.Assign(targets=targets)]):
            return {target.target.value for target in targets if isinstance(target.target, libcst.Name)}
        case libcst.SimpleStatementLine(body=[libcst.AnnAssign(target=libcst.Name(value=target))]):
            return {target}
        case libcst.SimpleStatementLine(body=[libcst.TypeAlias(name=name)]):
            return {name.value}
        case _:
            return set()


def _small_statement_of(small: libcst.BaseSmallStatement) -> Statement:  # noqa: WPS212 - a return for each kind
    match small:
        case libcst.Import() | libcst.ImportFrom():
            return Statement.IMPORT
        # an assignment to an attribute, an item or several names changes what is there: it stays where it is
        case libcst.Assign(targets=targets) if all(isinstance(target.target, libcst.Name) for target in targets):
            return Statement.ASSIGNMENT
        case libcst.AnnAssign(target=libcst.Name()):
            return Statement.ANNOTATION
        case libcst.TypeAlias():
            return Statement.TYPE_ALIAS
        case libcst.Expr(value=libcst.SimpleString() | libcst.ConcatenatedString()):
            return Statement.DOCSTRING
        case _:
            return Statement.OTHER


def _keyword(argument: libcst.Arg) -> str:
    return "" if argument.keyword is None else argument.keyword.value


def _is_type_checking(test: libcst.BaseExpression) -> bool:
    match test:
        case libcst.Name(value="TYPE_CHECKING") | libcst.Attribute(attr=libcst.Name(value="TYPE_CHECKING")):
            return True
        case _:
            return False


def _is_main(test: libcst.BaseExpression) -> bool:
    match test:
        case libcst.Comparison(
            left=libcst.Name(value="__name__"),
            comparisons=[libcst.ComparisonTarget(operator=libcst.Equal(), comparator=libcst.SimpleString() as module)],
        ):
            return module.evaluated_value == "__main__"
        case _:
            return False


def _holds_only_imports(statement: libcst.If | libcst.Try) -> bool:
    """An `if` or a `try` of imports alone, such as an import of a backport, with a fallback assignment at most.

    A `raise` counts too: an import of an extra that fails with an error of its own is an import all the same.
    """
    smalls = list(_small_statements(statement))
    allowed = libcst.Import | libcst.ImportFrom | libcst.Pass | libcst.Assign | libcst.Raise
    return all(isinstance(small, allowed) for small in smalls) and any(
        isinstance(small, libcst.Import | libcst.ImportFrom) for small in smalls
    )


def _small_statements(  # noqa: WPS231 - each kind of block of an `if` and a `try`, read in place
    statement: libcst.BaseStatement,
) -> Iterator[libcst.CSTNode]:
    """The simple statements of a statement and of the blocks inside it; a statement of another kind as it is."""
    blocks: list[libcst.BaseSuite] = []
    match statement:
        case libcst.SimpleStatementLine(body=body):
            yield from body
        case libcst.If(body=body, orelse=libcst.If() as elif_):
            blocks.append(body)
            yield from _small_statements(elif_)
        case libcst.If(body=body, orelse=orelse):
            blocks += [body] if orelse is None else [body, orelse.body]
        case libcst.Try(body=body, handlers=handlers, orelse=orelse, finalbody=finalbody):
            blocks += [body, *(except_handler.body for except_handler in handlers)]
            blocks += [block.body for block in (orelse, finalbody) if block is not None]
        case _:
            yield statement

    for block in blocks:
        match block:
            case libcst.IndentedBlock(body=inner):
                for inner_statement in inner:
                    yield from _small_statements(inner_statement)
            case libcst.SimpleStatementSuite(body=inner):
                yield from inner
            case _:  # pragma: no cover  # libcst has no other block
                raise AssertionError(block)
