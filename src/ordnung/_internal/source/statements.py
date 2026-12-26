"""The bodies of a module as spans of statements: the one place that walks the statements `ast` parsed.

A span is what the rest of the reading takes of a statement: the lines it takes, the comments above and on it, the
member it makes, and the names it binds.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from itertools import takewhile
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Statement
from ordnung._internal.source.annotations import Declarations
from ordnung._internal.source.comments import is_noqa
from ordnung._internal.source.members import MemberReader, bound_names, statement_of
from ordnung._internal.source.scopes import Function

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from ordnung._internal.domain.body import Owner
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.member import Member
    from ordnung._internal.source.lines import SourceLines
    from ordnung._internal.source.members import Statements
    from ordnung._internal.source.scopes import Definition, Scope, Scopes


@dataclass(frozen=True, slots=True)
class Line:
    """A line between statements: blank, or a comment alone."""

    # as written, with its end
    text: bytes
    # `None` for a blank line
    comment: str | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Span:
    """Statements as written: one, or the simple statements of a line, as `a = 1; b = 2`."""

    # the blank and comment lines between the statements above and these
    leading: tuple[Line, ...]
    # their first line, the first decorator of a definition; from 1
    first: int
    # their last line, with the comments that end a block of theirs
    last: int
    # where the first statement starts, past its decorators: the line from 1, the column from 0 in bytes
    line: int
    column: int
    # at the end of a decorator, of the `def` or `class`, or of a simple statement
    noqa_lines: tuple[int, ...]
    # the member the statements make, named by the first of them
    member: Member
    # by a definition or an assignment
    binds: frozenset[str]
    # it moves with the span above: an overload or a setter of the function above, the docstring of an assignment
    goes_with_previous: bool
    # a class that calls, in its body and not in a function of it, a function its body defines
    calls_own_function: bool


@dataclass(frozen=True, slots=True, kw_only=True)
class BodySpans:
    """A body of a module as its spans, the class that owns it, and the scope it binds its names in."""

    owner: Owner | None
    scope: Scope
    spans: tuple[Span, ...]
    # whether the decorator of a function may read its signature as it registers it
    registers: Callable[[Function], bool]


def body_spans(
    module: ast.Module, lines: SourceLines, scopes: Scopes, *, registers: Condition, postponed: bool
) -> list[BodySpans]:
    """The bodies of a module, each class inside a body before the body, the module last.

    `registers` matches a function whose decorator may register it. A class on one line, as `class A: pass`, has no
    body of its own; the lines above the first statement of the module head it, and stay out of its spans.
    """
    return _Reader(lines, scopes, registers, postponed=postponed).read(module)


def imports_lazy_annotations(module: ast.Module) -> bool:
    """Whether a module imports `annotations` from `__future__`, which makes its annotations lazy.

    Such an import stands at the top of the module, nowhere else.
    """
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in module.body
    )


class _Reader:  # noqa: WPS214 - each question of where a statement starts and ends, in one place
    """Reads the bodies of a module from its statements, by the lines they take."""

    __slots__ = ("_declarations", "_lines", "_postponed", "_registers", "_scopes")

    def __init__(self, lines: SourceLines, scopes: Scopes, registers: Condition, *, postponed: bool) -> None:
        self._lines = lines
        self._scopes = scopes
        self._registers = registers
        self._postponed = postponed

    def read(self, module: ast.Module) -> list[BodySpans]:
        self._declarations = Declarations(module, self._scopes)
        read = list(self._classes_in(module, ()))
        if module.body:
            # the lines above the first statement head the module: they stay
            above = self._first_line(module.body[0]) - 1
            read.append(self._body(module.body, above, owner=None, scope=self._scopes.module))
        return read

    def _classes_in(self, node: ast.AST, classes: tuple[str, ...]) -> Iterator[BodySpans]:
        statements = (child for child in ast.iter_child_nodes(node) if not isinstance(child, ast.expr))
        # a class is made by a statement alone: no expression holds one
        for child in statements:
            inside = (*classes, child.name) if isinstance(child, ast.ClassDef) else classes
            yield from self._classes_in(child, inside)
            if isinstance(child, ast.ClassDef):
                body = self._class(child, ".".join(inside))
                if body is not None:
                    yield body

    def _class(self, node: ast.ClassDef, name: str) -> BodySpans | None:
        header_end = self._header_end(node)
        if header_end >= node.body[0].lineno:
            # a class on one line
            return None

        scope = self._scopes.of_class[node]
        around = scope.parent
        if around is None:  # pragma: no cover  # a class is inside a module at least
            raise AssertionError(node)
        owner = self._member_reader(around, frozenset()).owner_of(node, name)
        return self._body(node.body, header_end, owner=owner, scope=scope)

    def _body(self, statements: Sequence[ast.stmt], above: int, *, owner: Owner | None, scope: Scope) -> BodySpans:
        """A body read from its statements; the lines after line `above` and before them go with the first."""
        same_line: list[list[ast.stmt]] = []
        for statement in statements:
            if same_line and statement.lineno == same_line[-1][-1].end_lineno:
                same_line[-1].append(statement)
            else:
                same_line.append([statement])
        on_lines = [tuple(each) for each in same_line]

        # A class alias such as `copy = count` is a method alias only for a function target.
        member_names = frozenset(
            name
            for each in on_lines
            if owner is None or isinstance(each[0], ast.FunctionDef | ast.AsyncFunctionDef)
            for name in bound_names(each)
        )
        reader = self._member_reader(scope, member_names)
        spans: list[Span] = []
        previous: Statements = ()
        for each in on_lines:
            spans.append(self._span(each, above, reader=reader, previous=previous))
            above = spans[-1].last
            previous = each

        return BodySpans(
            owner=owner,
            scope=scope,
            spans=tuple(spans),
            registers=lambda function: self._registers.matches(reader.member_of((function,))),
        )

    def _span(self, statements: Statements, above: int, *, reader: MemberReader, previous: Statements) -> Span:
        """The span of statements on their lines, below the line `above` and the `previous` statements."""
        start = self._first_line(statements[0])
        leading = tuple(
            Line(self._lines.text(line), None if self._lines.is_blank(line) else self._lines.comment(line))
            for line in range(above + 1, start)
        )
        return Span(
            leading=leading,
            first=start,
            last=self._last(statements[-1]),
            line=statements[0].lineno,
            column=statements[0].col_offset,
            noqa_lines=self._noqa_lines(statements),
            member=reader.member_of(statements),
            binds=frozenset(bound_names(statements)),
            goes_with_previous=_goes_with(statements, previous, leading=leading),
            calls_own_function=_calls_own_function(statements),
        )

    def _last(self, statement: ast.stmt) -> int:
        """The last line of a statement, with the comments at the end of its last block that are as deep as the block."""
        end = statement.end_lineno or statement.lineno
        block = _last_block(statement)
        if not block or self._lines.indent(block[0].lineno) != block[0].col_offset:
            # no block, or one on the line of its header
            return end

        depth = block[0].col_offset
        between = takewhile(self._lines.is_between, range(end + 1, len(self._lines) + 1))
        as_deep = takewhile(lambda line: self._lines.is_blank(line) or self._lines.indent(line) >= depth, between)
        return max((line for line in as_deep if not self._lines.is_blank(line)), default=end)

    def _header_end(self, node: Definition) -> int:
        """The line that ends the header of a definition, the line of its colon: that of its body, for a body on it."""
        first = node.body[0]
        if self._lines.indent(first.lineno) != first.col_offset:
            # the body goes on, after the colon, on the line of the header
            return first.lineno
        line = self._first_line(first) - 1
        while line > node.lineno and self._lines.is_between(line):
            line -= 1
        return line

    def _noqa_lines(self, statements: Statements) -> tuple[int, ...]:
        """The comments at the end of the lines that name a member: its decorators, and its `def`, `class` or line."""
        match statements:
            case [ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef() as definition]:
                ends = [self._lines.decorator(decorator.lineno)[1] for decorator in definition.decorator_list]
                ends.append(self._header_end(definition))
            case [statement] if _last_block(statement):
                # a compound statement names no member
                ends = []
            case _:
                ends = [statements[-1].end_lineno or statements[-1].lineno]
        return tuple(line for line in ends if (comment := self._lines.comment(line)) and is_noqa(comment))

    def _member_reader(self, scope: Scope, member_names: frozenset[str]) -> MemberReader:
        return MemberReader(
            qualified_names=lambda node, line: self._scopes.qualified_names(node, scope, line=line),
            member_names=member_names,
            declarations=self._declarations,
            postponed=self._postponed,
        )

    def _first_line(self, statement: ast.stmt) -> int:
        if isinstance(statement, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef) and statement.decorator_list:
            first, _ = self._lines.decorator(statement.decorator_list[0].lineno)
            return first
        return statement.lineno


def _last_block(statement: ast.stmt) -> list[ast.stmt]:  # noqa: WPS212 - a return for each compound statement
    """The block a compound statement ends with; none for a simple statement."""
    match statement:
        case (
            ast.FunctionDef(body=body)
            | ast.AsyncFunctionDef(body=body)
            | ast.ClassDef(body=body)
            | ast.With(body=body)
            | ast.AsyncWith(body=body)
        ):
            return body
        case (
            ast.If(body=body, orelse=orelse)
            | ast.For(body=body, orelse=orelse)
            | ast.AsyncFor(body=body, orelse=orelse)
            | ast.While(body=body, orelse=orelse)
        ):
            return orelse or body
        case ast.Try(orelse=orelse, finalbody=finalbody) | ast.TryStar(orelse=orelse, finalbody=finalbody) if (
            finalbody or orelse
        ):
            return finalbody or orelse
        case ast.Try(handlers=[*_, last]) | ast.TryStar(handlers=[*_, last]):
            return last.body
        case ast.Match(cases=cases):
            return cases[-1].body
        case _:
            return []


def _goes_with(statements: Statements, previous: Statements, *, leading: tuple[Line, ...]) -> bool:
    """Whether statements move with those above them: an overload, a setter, the docstring of an attribute."""
    match statements, previous:
        case [ast.FunctionDef() | ast.AsyncFunctionDef() as function], [
            ast.FunctionDef() | ast.AsyncFunctionDef() as above
        ]:
            return function.name == above.name and (
                _has_overload(above)
                or any(_decorates_name(decorator, function.name) for decorator in function.decorator_list)
            )
        case [_], [ast.Assign() | ast.AnnAssign() | ast.TypeAlias()] if not leading:
            return statement_of(statements) is Statement.DOCSTRING
        case _:
            return False


def _has_overload(function: Function) -> bool:
    # shortcut: by the written name, `overload` or `<module>.overload`; the full names through the imports come later
    return any(
        (isinstance(decorator, ast.Name) and decorator.id == "overload")
        or (isinstance(decorator, ast.Attribute) and decorator.attr == "overload")
        for decorator in function.decorator_list
    )


def _decorates_name(decorator: ast.expr, name: str) -> bool:
    """`@name.setter` and the like: a decorator that is an attribute of the function defined above."""
    return isinstance(decorator, ast.Attribute) and isinstance(decorator.value, ast.Name) and decorator.value.id == name


def _calls_own_function(statements: Statements) -> bool:
    """Whether statements are a class that calls, in its body and not in a function of it, a function it defines."""
    match statements:
        case [ast.ClassDef(body=body)]:
            functions = {inner.name for inner in body if isinstance(inner, Function)}
            calls = (node for inner in body if not isinstance(inner, Function) for node in ast.walk(inner))
            return any(
                isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions
                for call in calls
            )
        case _:
            return False
