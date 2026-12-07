"""A module of Python read into plain data, and written back with each of its bodies in an order decided elsewhere."""

from __future__ import annotations

import ast
import codecs
import dataclasses
import functools
import re
from typing import TYPE_CHECKING, override

from ordnung._internal.domain.body import Body, Owner, Part
from ordnung._internal.source import names
from ordnung._internal.source.code_parts import CodePart, Line, Stretch, cut, join
from ordnung._internal.source.lines import SourceLines, StatementLines, first_line
from ordnung._internal.source.members import MemberReader, bound_names
from ordnung._internal.source.scopes import Scopes

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence

    from ordnung._internal.domain.member import Member
    from ordnung._internal.source.code_parts import CodeSection, SectionComments
    from ordnung._internal.source.scopes import Scope

_PRAGMA_SKIP = re.compile(r"#\s*ordnung:\s*skip\s*$")
_PRAGMA_SKIP_FILE = re.compile(rb"^\s*#\s*ordnung:\s*skip-file\s*$", re.MULTILINE)


class SourceError(Exception):
    """The source is no Python that `ast` can read."""

    def __init__(self, line: int, column: int, reason: str) -> None:
        """Take where the source fails to parse, the line from 1 and the column from 0, and why."""
        super().__init__(line, column, reason)  # the arguments again, so a process can hand the error back

        self.line = line
        self.column = column
        self.reason = reason

    @override
    def __str__(self) -> str:
        return f"{self.line}:{self.column}: {self.reason}"


class UnexpectedChangeError(Exception):
    """The module written holds more than its parts moved: a bug of ordnung, the file must not be written."""


class SourceFile:
    """A module read: its bodies, each a class inside a body before the body itself."""

    __slots__ = ("_bom", "_lines", "_read", "_source", "bodies")

    def __init__(self, source: bytes, lines: SourceLines | None, read: Sequence[_ReadBody], bom: bytes = b"") -> None:
        self._source = source
        self._lines = lines
        self._read = tuple(read)
        self._bom = bom  # the mark of UTF-8 that starts the file, kept at its start

        self.bodies = tuple(body.body for body in read)

    @classmethod
    def read(
        cls,
        source: bytes,
        *,
        section_comments: SectionComments,
        target_version: names.TargetVersion,
        registers: Callable[[Member], bool],
    ) -> SourceFile:
        """Read the bodies of a module; none of a file under `# ordnung: skip-file` or of a class under `# ordnung: skip`.

        `registers` tells a function whose decorator may read its signature as it registers it.
        Raises `SourceError` for a source `ast` cannot read.
        """
        if _PRAGMA_SKIP_FILE.search(source):
            return cls(source, None, ())

        bom = codecs.BOM_UTF8 if source.startswith(codecs.BOM_UTF8) else b""
        module, lines = _parsed(source.removeprefix(bom))
        reader = _Reader(
            lines,
            Scopes(module),
            section_comments=section_comments,
            eager_annotations=not target_version.lazy_annotations and not _has_lazy_annotations(module),
            registers=registers,
        )
        return cls(source, lines, reader.read(module), bom)

    def write(self, arrangements: Sequence[Sequence[int]]) -> bytes:
        """The source with the parts of each body in its arrangement: indices of its `parts`, one for each of `bodies`.

        Raises `UnexpectedChangeError` when the module written holds more than its parts moved: a bug of ordnung.
        """
        if self._lines is None or all(list(arrangement) == sorted(arrangement) for arrangement in arrangements):
            return self._source

        writer = _Writer(self._lines, self._read, arrangements)
        written = self._bom + b"".join(writer.lines_of(1, len(self._lines)))
        if not self._source.endswith((b"\n", b"\r")) and written.endswith(self._lines.newline):
            written = written.removesuffix(self._lines.newline)

        if _code_lines(written.removeprefix(self._bom)) != _code_lines(
            self._source.removeprefix(self._bom)
        ):  # pragma: no cover  # a bug
            raise UnexpectedChangeError
        ast.parse(written)
        return written


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _ReadBody:
    """A body read, with the parts it was cut into and the lines they take, which writing it needs."""

    body: Body
    code_parts: list[CodePart | CodeSection]
    first: int  # the first line of its parts, the lines above them included
    last: int  # the last line of its parts; the comments that end it, after them, stay where they are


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
            first = first_line(module.body[0])
            read.append(self._body(module.body, first, None, self._scopes.module))
        return read

    def _classes_in(self, node: ast.AST, classes: tuple[str, ...]) -> Iterator[_ReadBody]:
        for child in ast.iter_child_nodes(node):
            inside = (*classes, child.name) if isinstance(child, ast.ClassDef) else classes
            yield from self._classes_in(child, inside)
            if isinstance(child, ast.ClassDef):
                body = self._class(child, ".".join(inside))
                if body is not None:
                    yield body

    def _class(self, node: ast.ClassDef, name: str) -> _ReadBody | None:
        header_end = self._statement_lines.header_end(node)
        if header_end >= node.body[0].lineno:
            return None  # a class on one line
        comment = self._lines.comment(header_end)
        if comment is not None and _PRAGMA_SKIP.search(comment):
            return None

        scope = self._scopes.of_class[node]
        around = scope.parent
        if around is None:  # pragma: no cover  # a class is inside a module at least
            raise AssertionError(node)
        owner = Owner(name=name, line=node.lineno, member=self._member_reader(around, frozenset()).read((node,)))
        return self._body(node.body, header_end + 1, owner, scope)

    def _body(self, statements: Sequence[ast.stmt], first: int, owner: Owner | None, scope: Scope) -> _ReadBody:
        stretches = self._stretches(statements, first, with_leading=owner is not None)
        code_parts = cut(stretches, self._section_comments)
        reader = self._member_reader(
            scope, frozenset(name for stretch in stretches for name in bound_names(stretch.written))
        )

        needs = names.needs(
            code_parts,
            scope,
            self._scopes,
            eager_annotations=self._eager_annotations,
            registers=lambda function: self._registers(reader.read((function,))),
        )
        reads = names.reads(code_parts, scope, self._scopes, owners=_owners(owner))

        parts = tuple(_part_of(code_parts, index, reader) for index in range(len(code_parts)))
        body = Body(owner=owner, parts=parts, needs=frozenset(needs), reads=frozenset(reads))
        top = stretches[0].first - len(stretches[0].leading)
        return _ReadBody(body=body, code_parts=code_parts, first=top, last=stretches[-1].last)

    def _stretches(self, statements: Sequence[ast.stmt], first: int, *, with_leading: bool) -> list[Stretch]:
        """The statements of a body by the lines they take: those of a line together, as `a = 1; b = 2`."""
        groups: list[list[ast.stmt]] = []
        for statement in statements:
            if groups and statement.lineno == groups[-1][-1].end_lineno:
                groups[-1].append(statement)
            else:
                groups.append([statement])

        stretches: list[Stretch] = []
        above = first - 1 if with_leading else first_line(groups[0][0]) - 1  # the module keeps its head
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
            assignments_are_fields=False,
        )


class _Writer:
    """Writes the lines of a module, each body read in its arrangement, the bodies inside it in theirs."""

    __slots__ = ("_bodies", "_lines")

    def __init__(self, lines: SourceLines, read: Sequence[_ReadBody], arrangements: Sequence[Sequence[int]]) -> None:
        self._lines = lines
        self._bodies = sorted(zip(read, arrangements, strict=True), key=lambda pair: pair[0].first)

    def lines_of(self, first: int, last: int, *, writing: _ReadBody | None = None) -> list[bytes]:
        """The lines from `first` to `last`, each body among them written in its arrangement.

        `writing` is the body these lines are a part of: written already, it is not written again.
        """
        written: list[bytes] = []
        line = first
        for body, arrangement in self._bodies:
            if body is writing or body.first < line or body.last > last:
                continue  # the body written, before the lines asked, inside a body taken already, or past them
            written += [self._lines.text(number) for number in range(line, body.first)]
            written += join(body.code_parts, arrangement, functools.partial(self._lines_inside, body))
            line = body.last + 1
        written += [self._lines.text(number) for number in range(line, last + 1)]
        return written

    def _lines_inside(self, body: _ReadBody, stretch: Stretch) -> list[bytes]:
        return self.lines_of(stretch.first, stretch.last, writing=body)


def _parsed(text: bytes) -> tuple[ast.Module, SourceLines]:
    """A source parsed, and its lines; a source with no end of line at its end read as if it had one.

    Raises `SourceError` for a source `ast` cannot read.
    """
    ended = text if not text or text.endswith((b"\n", b"\r")) else b"".join((text, b"\n"))
    try:
        return ast.parse(ended), SourceLines(ended)
    except SyntaxError as error:
        column = max((error.offset or 1) - 1, 0)  # from 0, as `offset` counts from 1
        raise SourceError(line=error.lineno or 1, column=column, reason=error.msg) from error


def _part_of(code_parts: Sequence[CodePart | CodeSection], index: int, reader: MemberReader) -> Part:
    code_part = code_parts[index]
    if not isinstance(code_part, CodePart):
        below = code_parts[index + 1]  # a section heads the part right below it
        line = below.first_statement.lineno if isinstance(below, CodePart) else 0
        return Part(member=None, is_section=True, line=line, column=0)

    statement = code_part.first_statement
    member = None if code_part.is_barrier else reader.read(code_part.stretches[0].written)
    return Part(member=member, is_section=False, line=statement.lineno, column=statement.col_offset)


def _owners(owner: Owner | None) -> frozenset[str]:
    """What the methods of a class read its members by: `self`, `cls`, or the name of the class; none in a module."""
    # shortcut: by the names as written, `self` and `cls`; a method with another first parameter reads by that
    if owner is None:
        return frozenset()
    return frozenset(("self", "cls", owner.name.rpartition(".")[2]))


def _has_lazy_annotations(module: ast.Module) -> bool:
    """Whether a module imports `annotations` from `__future__`, which makes its annotations lazy."""
    return any(
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and any(alias.name == "annotations" for alias in node.names)
        for node in ast.walk(module)
    )


def _code_lines(source: bytes) -> list[bytes]:
    """The lines of a source that are not blank, sorted: what moving its parts leaves as it was."""
    return sorted(line.rstrip(b"\r\n") for line in source.splitlines() if line.strip())
