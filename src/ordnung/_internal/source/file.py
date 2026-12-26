"""A module of Python read into plain data, and written back with each of its bodies in an order decided elsewhere."""

from __future__ import annotations

import ast
import codecs
import sys
import warnings
from contextlib import contextmanager
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Self, override

from ordnung._internal.domain.body import Barrier, Body, Owner, Part
from ordnung._internal.source.comments import Pragma, parse_pragma, skips_file
from ordnung._internal.source.dependencies import PartReads
from ordnung._internal.source.lines import SourceLines
from ordnung._internal.source.parts import CodePart, join, split
from ordnung._internal.source.scopes import Scopes
from ordnung._internal.source.statements import body_spans, imports_lazy_annotations

if TYPE_CHECKING:
    from collections.abc import Generator, Iterator, Sequence

    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.plan import Plan
    from ordnung._internal.source.parts import CodeSection, SectionComments
    from ordnung._internal.source.statements import BodySpans, Span


# each level of a tree takes a few calls to read: this reads a tree as deep as `ast` parses
_READING_RECURSION_LIMIT = 20_000


class SourceError(Exception):
    """Python could not parse the source."""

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
    """Reordering changed the source beyond the allowed moves. Abort before writing."""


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
        registers: Condition,
    ) -> Self:
        """Read the bodies and the comments of a module; none of a file under `# ordnung: skip-file`.

        `registers` matches a function whose decorator may read its signature as it registers it.
        Raises `SourceError` for a source `ast` cannot read.
        """
        bom = codecs.BOM_UTF8 if source.startswith(codecs.BOM_UTF8) else b""
        with _deep_recursion():
            try:
                module, lines = _parse(source.removeprefix(bom))
            except SourceError:
                if skips_file(source.removeprefix(bom)):
                    return cls(source, None, ())
                raise

            if any(
                lines.is_between(comment.line) and parse_pragma(comment.text) == Pragma.SKIP_FILE
                for comment in lines.comments
            ):
                return cls(source, None, ())

            scopes = Scopes(module)
            postponed = imports_lazy_annotations(module)
            eager_annotations = not target_version.lazy_annotations and not postponed
            read = [
                _read_body(body, scopes, section_comments=section_comments, eager_annotations=eager_annotations)
                for body in body_spans(module, lines, scopes, registers=registers, postponed=postponed)
            ]
        return cls(source, lines, read, bom)

    def without_noqa(self, lines: set[int]) -> Iterator[tuple[int, int, Body]]:
        """Yield each line, body index and body that would change if that one noqa were removed.

        Removing a naming comment only lifts a barrier. All parts, scopes and dependency indices stay valid.
        A second suppression or an independent barrier keeps the part fixed.
        """
        for index, read in enumerate(self._read):
            for line, body in read.without_noqa(lines):
                yield line, index, body

    def write(self, plans: Sequence[Plan]) -> bytes:
        """The source with the parts of each body in the permutation of its plan, one plan for each of `bodies`.

        Raises `UnexpectedChangeError` when the module written holds more than its parts moved: a bug of ordnung.
        """
        if self._lines is None or all(list(plan.permutation) == sorted(plan.permutation) for plan in plans):
            return self._source

        writer = _Writer(self._lines, self._read, plans)
        output = self._bom + b"".join(writer.lines_of(1, len(self._lines)))
        if not self._source.endswith((b"\n", b"\r")) and output.endswith(self._lines.newline):
            output = output.removesuffix(self._lines.newline)

        if _code_lines(output.removeprefix(self._bom)) != _code_lines(
            self._source.removeprefix(self._bom)
        ):  # pragma: no cover  # a bug
            raise UnexpectedChangeError
        _parse_quietly(output)
        return output


@dataclass(frozen=True, slots=True, kw_only=True)
class _ReadBody:
    """A body read, with the parts it was split into and the lines they take, which writing it needs."""

    body: Body
    code_parts: list[CodePart | CodeSection]
    # the first line of its parts, the lines above them included
    first: int
    # the last line of its parts; the comments that end it, after them, stay where they are
    last: int

    def without_noqa(self, lines: set[int]) -> Iterator[tuple[int, Body]]:
        """Restore one member at a time, keeping all other barriers intact."""
        for position, part in enumerate(self.code_parts):
            if not isinstance(part, CodePart) or part.fixed:
                continue

            suppressed = part.noqa_lines
            if len(suppressed) == 1 and suppressed[0] in lines:
                parts = list(self.body.parts)
                parts[position] = replace(parts[position], content=part.spans[0].member)
                yield suppressed[0], replace(self.body, parts=tuple(parts))


class _Writer:
    """Writes the lines of a module, each body read in its permutation, the bodies inside it in theirs."""

    __slots__ = ("_bodies", "_lines")

    def __init__(self, lines: SourceLines, read: Sequence[_ReadBody], plans: Sequence[Plan]) -> None:
        self._lines = lines
        self._bodies = sorted(zip(read, plans, strict=True), key=lambda planned: planned[0].first)

    def lines_of(self, first: int, last: int, *, writing: _ReadBody | None = None) -> list[bytes]:
        """The lines from `first` to `last`, each body among them written in its permutation.

        `writing` is the body these lines are a part of: written already, it is not written again.
        """
        output: list[bytes] = []
        line = first
        for body, plan in self._bodies:
            if body is writing or body.first < line or body.last > last:
                # the body written, before the lines asked, inside a body taken already, or past them
                continue
            output += [self._lines.text(number) for number in range(line, body.first)]
            output += join(
                body.code_parts,
                plan.permutation,
                entry_indices=plan.entry_indices,
                code_of=partial(self._lines_inside, body),
            )
            line = body.last + 1
        output += [self._lines.text(number) for number in range(line, last + 1)]
        return output

    def _lines_inside(self, body: _ReadBody, span: Span) -> list[bytes]:
        return self.lines_of(span.first, span.last, writing=body)


@contextmanager
def _deep_recursion() -> Generator[None]:
    """Let the reading of a tree recurse as deep as the tree nests; raise `SourceError` for one nested deeper still.

    A generated expression, as a polynomial of thousands of terms, nests deeper than the 1000 calls Python allows.
    """
    allowed = sys.getrecursionlimit()
    sys.setrecursionlimit(max(allowed, _READING_RECURSION_LIMIT))
    try:
        yield
    except RecursionError as error:
        raise SourceError(line=1, column=0, reason="the code nests too deep for ordnung to read") from error
    finally:
        sys.setrecursionlimit(allowed)


def _parse_quietly(source: bytes) -> ast.Module:
    """The tree of a source, with no `SyntaxWarning`: an invalid escape in a string is for the linters of the code."""
    with warnings.catch_warnings(action="ignore", category=SyntaxWarning):
        return ast.parse(source)


def _parse(text: bytes) -> tuple[ast.Module, SourceLines]:
    """A source parsed, and its lines; a source with no end of line at its end read as if it had one.

    Raises `SourceError` for a source `ast` cannot read.
    """
    newline = b"\r\n" if text.partition(b"\n")[0].endswith(b"\r") else b"\n"
    ended = text if not text or text.endswith((b"\n", b"\r")) else text + newline
    try:
        return _parse_quietly(ended), SourceLines(ended)
    except SyntaxError as error:
        # from 0, as `offset` counts from 1
        column = max((error.offset or 1) - 1, 0)
        raise SourceError(line=error.lineno or 1, column=column, reason=error.msg) from error


def _read_body(
    body: BodySpans,
    scopes: Scopes,
    *,
    section_comments: SectionComments,
    eager_annotations: bool,
) -> _ReadBody:
    """A body cut into its parts, and what the parts read of each other."""
    code_parts = split(body.spans, section_comments=section_comments)
    part_reads = PartReads(
        code_parts,
        body.scope,
        scopes,
        eager_annotations=eager_annotations,
        registers=body.registers,
    )
    read = Body(
        owner=body.owner,
        parts=tuple(_part_of(code_parts, index) for index in range(len(code_parts))),
        dependencies=frozenset(part_reads.dependencies()),
        reads=frozenset(part_reads.reads(_receivers(body.owner))),
        shadows=frozenset(part_reads.shadows()),
    )
    first, last = body.spans[0], body.spans[-1]
    return _ReadBody(body=read, code_parts=code_parts, first=first.first - len(first.leading), last=last.last)


def _part_of(code_parts: Sequence[CodePart | CodeSection], index: int) -> Part:
    code_part = code_parts[index]
    if not isinstance(code_part, CodePart):
        # a section heads the part right below it
        below = code_parts[index + 1]
        line = below.spans[0].line if isinstance(below, CodePart) else 0
        return Part(content=Barrier.SECTION, line=line, column=0)

    span = code_part.spans[0]
    content = Barrier.CODE if code_part.fixed or code_part.noqa_lines else span.member
    return Part(content=content, line=span.line, column=span.column)


def _receivers(owner: Owner | None) -> frozenset[str]:
    """What the methods of a class read its members by: `self`, `cls`, or the name of the class; none in a module."""
    # shortcut: by the names as written, `self` and `cls`; a method with another first parameter reads by that
    if owner is None:
        return frozenset()
    return frozenset(("self", "cls", owner.name.rpartition(".")[2]))


def _code_lines(source: bytes) -> list[bytes]:
    """The lines of a source that are not blank, sorted: what moving its parts leaves as it was."""
    return sorted(line.rstrip(b"\r\n") for line in source.splitlines() if line.strip())
