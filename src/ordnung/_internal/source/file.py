"""A module of Python read into plain data, and written back with each of its bodies in an order decided elsewhere."""

from __future__ import annotations

import ast
import codecs
from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Self, override

from ordnung._internal.domain.body import Body, Owner, Part
from ordnung._internal.source.code_parts import CodePart, Line, Stretch, cut, join
from ordnung._internal.source.comments import skips_file
from ordnung._internal.source.lines import SourceLines, StatementLines, first_line
from ordnung._internal.source.members import MemberReader, bound_names
from ordnung._internal.source.names import needs, reads, shadows
from ordnung._internal.source.scopes import Scopes

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from ordnung._internal.domain.member import Member
    from ordnung._internal.source.code_parts import CodeSection, SectionComments
    from ordnung._internal.source.lines import Comment
    from ordnung._internal.source.scopes import Scope


class SourceError(Exception):
    """The source is no Python that `ast` can read."""

    def __init__(self, line: int, column: int, reason: str) -> None:
        """Take where the source fails to parse, the line from 1 and the column from 0, and why."""
        # the arguments again, so a process can hand the error back
        super().__init__(line, column, reason)

        self.line = line
        self.column = column
        self.reason = reason

    @override
    def __str__(self) -> str:
        return f"{self.line}:{self.column}: {self.reason}"


class UnexpectedChangeError(Exception):
    """The module written holds more than its parts moved: a bug of ordnung, the file must not be written."""


class TargetVersion(StrEnum):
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
        return self.minor >= TargetVersion.PY314.minor


class SourceFile:
    """A module read: its bodies, each a class inside a body before the body itself."""

    __slots__ = ("_bom", "_lines", "_read", "_source", "bodies", "comments")

    def __init__(self, source: bytes, lines: SourceLines | None, read: Sequence[_ReadBody], bom: bytes = b"") -> None:
        self._source = source
        self._lines = lines
        self._read = tuple(read)
        # the mark of UTF-8 that starts the file, kept at its start
        self._bom = bom

        self.bodies = tuple(body.body for body in read)
        self.comments = () if lines is None else lines.comments

    @classmethod
    def read(
        cls,
        source: bytes,
        *,
        section_comments: SectionComments,
        target_version: TargetVersion,
        registers: Callable[[Member], bool],
    ) -> Self:
        """Read the bodies and the comments of a module; none of a file under `# ordnung: skip-file`.

        `registers` tells a function whose decorator may read its signature as it registers it.
        Raises `SourceError` for a source `ast` cannot read.
        """
        if skips_file(source):
            return cls(source, None, ())

        bom = codecs.BOM_UTF8 if source.startswith(codecs.BOM_UTF8) else b""
        module, lines = _parse(source.removeprefix(bom))
        reader = _Reader(
            lines,
            Scopes(module),
            section_comments=section_comments,
            eager_annotations=not target_version.lazy_annotations and not _has_lazy_annotations(module),
            registers=registers,
        )
        return cls(source, lines, reader.read(module), bom)

    def without(self, comment: Comment) -> bytes:
        """The source with one of its `comments` taken out of its line, as if it was never written."""
        if self._lines is None:  # pragma: no cover  # a source with comments is one read
            raise AssertionError(comment)
        lines = [self._lines.text(number) for number in range(1, len(self._lines) + 1)]
        line = lines[comment.line - 1]
        end = line[len(line.rstrip(b"\r\n")) :]
        lines[comment.line - 1] = line[: comment.column].rstrip() + end
        return self._bom + b"".join(lines)

    def write(self, arrangements: Sequence[Sequence[int]], *, groups: Sequence[Sequence[int | None]]) -> bytes:
        """The source with the parts of each body in its arrangement: indices of its `parts`, one for each of `bodies`.

        Raises `UnexpectedChangeError` when the module written holds more than its parts moved: a bug of ordnung.
        """
        if self._lines is None or all(list(arrangement) == sorted(arrangement) for arrangement in arrangements):
            return self._source

        writer = _Writer(self._lines, self._read, arrangements, groups)
        written = self._bom + b"".join(writer.lines_of(1, len(self._lines)))
        if not self._source.endswith((b"\n", b"\r")) and written.endswith(self._lines.newline):
            written = written.removesuffix(self._lines.newline)

        if _code_lines(written.removeprefix(self._bom)) != _code_lines(
            self._source.removeprefix(self._bom)
        ):  # pragma: no cover  # a bug
            raise UnexpectedChangeError
        ast.parse(written)
        return written


@dataclass(frozen=True, slots=True, kw_only=True)
class _ReadBody:
    """A body read, with the parts it was cut into and the lines they take, which writing it needs."""

    body: Body
    code_parts: list[CodePart | CodeSection]
    # the first line of its parts, the lines above them included
    first: int
    # the last line of its parts; the comments that end it, after them, stay where they are
    last: int


class _Reader:
    """Reads the bodies of a module: each class inside a body before the body, the module last."""

    __slots__ = ("_eager_annotations", "_lines", "_registers", "_scopes", "_section_comments", "_statement_lines")

    def __init__(
        self,
        lines: SourceLines,
        scopes: Scopes,
        *,
        section_comments: SectionComments,
        eager_annotations: bool,
        registers: Callable[[Member], bool],
    ) -> None:
        self._lines = lines
        self._statement_lines = StatementLines(lines)
        self._scopes = scopes
        self._section_comments = section_comments
        self._eager_annotations = eager_annotations
        self._registers = registers

    def read(self, module: ast.Module) -> list[_ReadBody]:
        """The bodies of a module, each class inside a body before the body."""
        read = list(self._classes_in(module, ()))
        if module.body:
            # the lines above the first statement head the module: they stay
            above = first_line(module.body[0]) - 1
            read.append(self._body(module.body, above, owner=None, scope=self._scopes.module))
        return read

    def _classes_in(self, node: ast.AST, classes: tuple[str, ...]) -> Iterator[_ReadBody]:
        statements = (child for child in ast.iter_child_nodes(node) if not isinstance(child, ast.expr))
        # a class is made by a statement alone: no expression holds one
        for child in statements:
            inside = (*classes, child.name) if isinstance(child, ast.ClassDef) else classes
            yield from self._classes_in(child, inside)
            if isinstance(child, ast.ClassDef):
                body = self._class(child, ".".join(inside))
                if body is not None:
                    yield body

    def _class(self, node: ast.ClassDef, name: str) -> _ReadBody | None:
        header_end = self._statement_lines.header_end(node)
        if header_end >= node.body[0].lineno:
            # a class on one line
            return None

        scope = self._scopes.of_class[node]
        around = scope.parent
        if around is None:  # pragma: no cover  # a class is inside a module at least
            raise AssertionError(node)
        owner = Owner(name=name, line=node.lineno, member=self._member_reader(around, frozenset()).read((node,)))
        return self._body(node.body, header_end, owner=owner, scope=scope)

    def _body(self, statements: Sequence[ast.stmt], above: int, *, owner: Owner | None, scope: Scope) -> _ReadBody:
        """A body read from its statements; the lines after line `above` and before them go with the first."""
        stretches = self._stretches(statements, above)
        code_parts = cut(stretches, section_comments=self._section_comments)
        reader = self._member_reader(
            scope, frozenset(name for stretch in stretches for name in bound_names(stretch.written))
        )

        body = Body(
            owner=owner,
            parts=tuple(_part_of(code_parts, index, reader) for index in range(len(code_parts))),
            needs=frozenset(
                needs(
                    code_parts,
                    scope,
                    self._scopes,
                    eager_annotations=self._eager_annotations,
                    registers=lambda function: self._registers(reader.read((function,))),
                )
            ),
            reads=frozenset(reads(code_parts, scope, self._scopes, receivers=_receivers(owner))),
            shadows=frozenset(
                shadows(
                    code_parts,
                    scope,
                    self._scopes,
                    eager_annotations=self._eager_annotations,
                    registers=lambda function: self._registers(reader.read((function,))),
                )
            ),
        )
        top = stretches[0].first - len(stretches[0].leading)
        return _ReadBody(body=body, code_parts=code_parts, first=top, last=stretches[-1].last)

    def _stretches(self, statements: Sequence[ast.stmt], above: int) -> list[Stretch]:
        """The statements of a body by the lines they take: those of a line together, as `a = 1; b = 2`."""
        groups: list[list[ast.stmt]] = []
        for statement in statements:
            if groups and statement.lineno == groups[-1][-1].end_lineno:
                groups[-1].append(statement)
            else:
                groups.append([statement])

        stretches: list[Stretch] = []
        for group in groups:
            written = tuple(group)
            start = first_line(group[0])
            last = self._statement_lines.last(group[-1])
            leading = tuple(
                Line(self._lines.text(line), None if self._lines.is_blank(line) else self._lines.comment(line))
                for line in range(above + 1, start)
            )
            stretches.append(
                Stretch(
                    written=written,
                    leading=leading,
                    first=start,
                    last=last,
                    naming_comments=self._statement_lines.naming_comments(written),
                )
            )
            above = last
        return stretches

    def _member_reader(self, scope: Scope, member_names: frozenset[str]) -> MemberReader:
        return MemberReader(
            qualified_names=lambda node, line: self._scopes.qualified_names(node, scope, line=line),
            member_names=member_names,
        )


class _Writer:
    """Writes the lines of a module, each body read in its arrangement, the bodies inside it in theirs."""

    __slots__ = ("_bodies", "_lines")

    def __init__(
        self,
        lines: SourceLines,
        read: Sequence[_ReadBody],
        arrangements: Sequence[Sequence[int]],
        groups: Sequence[Sequence[int | None]],
    ) -> None:
        self._lines = lines
        self._bodies = sorted(zip(read, arrangements, groups, strict=True), key=lambda layout: layout[0].first)

    def lines_of(self, first: int, last: int, *, writing: _ReadBody | None = None) -> list[bytes]:
        """The lines from `first` to `last`, each body among them written in its arrangement.

        `writing` is the body these lines are a part of: written already, it is not written again.
        """
        written: list[bytes] = []
        line = first
        for body, arrangement, body_groups in self._bodies:
            if body is writing or body.first < line or body.last > last:
                # the body written, before the lines asked, inside a body taken already, or past them
                continue
            written += [self._lines.text(number) for number in range(line, body.first)]
            written += join(body.code_parts, arrangement, groups=body_groups, code_of=partial(self._lines_inside, body))
            line = body.last + 1
        written += [self._lines.text(number) for number in range(line, last + 1)]
        return written

    def _lines_inside(self, body: _ReadBody, stretch: Stretch) -> list[bytes]:
        return self.lines_of(stretch.first, stretch.last, writing=body)


def _parse(text: bytes) -> tuple[ast.Module, SourceLines]:
    """A source parsed, and its lines; a source with no end of line at its end read as if it had one.

    Raises `SourceError` for a source `ast` cannot read.
    """
    ended = text if not text or text.endswith((b"\n", b"\r")) else b"".join((text, b"\n"))
    try:
        return ast.parse(ended), SourceLines(ended)
    except SyntaxError as error:
        # from 0, as `offset` counts from 1
        column = max((error.offset or 1) - 1, 0)
        raise SourceError(line=error.lineno or 1, column=column, reason=error.msg) from error


def _part_of(code_parts: Sequence[CodePart | CodeSection], index: int, reader: MemberReader) -> Part:
    code_part = code_parts[index]
    if not isinstance(code_part, CodePart):
        # a section heads the part right below it
        below = code_parts[index + 1]
        line = below.first_statement.lineno if isinstance(below, CodePart) else 0
        return Part(member=None, is_section=True, line=line, column=0)

    statement = code_part.first_statement
    member = None if code_part.is_barrier else reader.read(code_part.stretches[0].written)
    return Part(member=member, is_section=False, line=statement.lineno, column=statement.col_offset)


def _receivers(owner: Owner | None) -> frozenset[str]:
    """What the methods of a class read its members by: `self`, `cls`, or the name of the class; none in a module."""
    # shortcut: by the names as written, `self` and `cls`; a method with another first parameter reads by that
    if owner is None:
        return frozenset()
    return frozenset(("self", "cls", owner.name.rpartition(".")[2]))


def _has_lazy_annotations(module: ast.Module) -> bool:
    """Whether a module imports `annotations` from `__future__`, which makes its annotations lazy.

    Such an import stands at the top of the module, nowhere else.
    """
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in module.body
    )


def _code_lines(source: bytes) -> list[bytes]:
    """The lines of a source that are not blank, sorted: what moving its parts leaves as it was."""
    return sorted(line.rstrip(b"\r\n") for line in source.splitlines() if line.strip())
