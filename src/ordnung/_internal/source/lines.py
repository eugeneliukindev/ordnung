"""The lines of a module as written: each as bytes with its end, the comment on it, and the lines of a statement."""

from __future__ import annotations

import ast
import io
import tokenize
from dataclasses import dataclass
from itertools import takewhile
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ordnung._internal.source.members import Statements
    from ordnung._internal.source.scopes import Definition


@dataclass(frozen=True, slots=True, kw_only=True)
class Comment:
    """A comment of a source: its line from 1, its column from 0 in bytes, and its text from its `#`."""

    line: int
    column: int
    text: str


class SourceLines:  # noqa: WPS214 - each question asked of the lines of a source, in one place
    """The lines of a source, numbered from 1, each with its end; and the comments `tokenize` finds on them.

    A line keeps its bytes as they are: its encoding, its indentation and its end, of Unix or of Windows.
    """

    __slots__ = ("_comments", "_lines", "comments", "newline")

    def __init__(self, source: bytes) -> None:
        """Take a source that `ast` parsed: `tokenize` reads it too."""
        self._lines = source.splitlines(keepends=True)
        ends = (_end(line) for line in self._lines)
        # of the first line that has one
        self.newline = next((end for end in ends if end), b"\n")
        self._comments: dict[int, Comment] = {}
        encoding = "utf-8"
        for token in tokenize.tokenize(io.BytesIO(source).readline):
            if token.type == tokenize.ENCODING:
                encoding = token.string
            elif token.type == tokenize.COMMENT:
                line, column = token.start
                # `tokenize` counts the characters of the line, the column of `ast` its bytes
                start = len(token.line[:column].encode(encoding))
                self._comments[line] = Comment(line=line, column=start, text=token.string)
        # each comment of the source, in the order of its lines
        self.comments = tuple(self._comments.values())

    def text(self, number: int) -> bytes:
        """A line as written, with its end."""
        return self._lines[number - 1]

    def comment(self, number: int) -> str | None:
        """The comment on a line, from its `#`; `None` for a line with none."""
        found = self._comments.get(number)
        return None if found is None else found.text

    def without(self, comment: Comment) -> bytes:
        """The source with one of its `comments` taken out of its line, as if it was never written."""
        lines = list(self._lines)
        line = lines[comment.line - 1]
        lines[comment.line - 1] = line[: comment.column].rstrip() + _end(line)
        return b"".join(lines)

    def is_blank(self, number: int) -> bool:
        """Whether a line holds nothing but whitespace."""
        return not self._lines[number - 1].strip()

    def is_between(self, number: int) -> bool:
        """Whether a line may stand between statements: blank, or a comment alone."""
        alone = number in self._comments and self._lines[number - 1].lstrip().startswith(b"#")
        return alone or self.is_blank(number)

    def indent(self, number: int) -> int:
        """How far a line is indented, in bytes of whitespace."""
        line = self._lines[number - 1]
        return len(line) - len(line.lstrip(b" \t\f"))

    def __len__(self) -> int:
        """How many lines there are."""
        return len(self._lines)


class StatementLines:
    """The lines a statement of a module takes, and the comments on the lines that name a member."""

    __slots__ = ("_lines",)

    def __init__(self, lines: SourceLines) -> None:
        """Take the lines of the module."""
        self._lines = lines

    def last(self, statement: ast.stmt) -> int:
        """The last line of a statement, with the comments at the end of its last block that are as deep as the block."""
        end = statement.end_lineno or statement.lineno
        block = last_block(statement)
        if not block or self._lines.indent(block[0].lineno) != block[0].col_offset:
            # no block, or one on the line of its header
            return end

        depth = block[0].col_offset
        between = takewhile(self._lines.is_between, range(end + 1, len(self._lines) + 1))
        as_deep = takewhile(lambda line: self._lines.is_blank(line) or self._lines.indent(line) >= depth, between)
        return max((line for line in as_deep if not self._lines.is_blank(line)), default=end)

    def header_end(self, node: Definition) -> int:
        """The line that ends the header of a definition, the line of its colon: that of its body, for a body on it."""
        first = node.body[0]
        if self._lines.indent(first.lineno) != first.col_offset:
            # the body goes on, after the colon, on the line of the header
            return first.lineno
        line = first.lineno - 1
        while line > node.lineno and self._lines.is_between(line):
            line -= 1
        return line

    def naming_comments(self, statements: Statements) -> tuple[str, ...]:
        """The comments at the end of the lines that name a member: its decorators, and its `def`, `class` or line."""
        match statements:
            case [ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef() as definition]:
                ends = [decorator.end_lineno or decorator.lineno for decorator in definition.decorator_list]
                ends.append(self.header_end(definition))
            case [statement] if last_block(statement):
                # a compound statement names no member
                ends = []
            case _:
                ends = [statements[-1].end_lineno or statements[-1].lineno]
        return tuple(comment for line in ends if (comment := self._lines.comment(line)) is not None)


def first_line(statement: ast.stmt) -> int:
    match statement:
        case (
            ast.FunctionDef(decorator_list=[first, *_])
            | ast.AsyncFunctionDef(decorator_list=[first, *_])
            | ast.ClassDef(decorator_list=[first, *_])
        ):
            return first.lineno
        case _:
            return statement.lineno


def last_block(statement: ast.stmt) -> list[ast.stmt]:  # noqa: WPS212 - a return for each compound statement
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


def _end(line: bytes) -> bytes:
    """The end of a line as written: of Unix, of Windows, or none for a last line with none."""
    return line[len(line.rstrip(b"\r\n")) :]
