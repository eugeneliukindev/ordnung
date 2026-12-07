"""A module of Python read into plain data, and written back with each of its bodies in an order decided elsewhere."""

from __future__ import annotations

import bisect
import dataclasses
import operator
import re
from typing import TYPE_CHECKING, ClassVar, override

import libcst.metadata  # noqa: WPS301 - it names libcst too

from ordnung._internal.domain.body import Body, Owner, Part
from ordnung._internal.source import names
from ordnung._internal.source.members import MemberReader, bound_names
from ordnung._internal.source.units import Unit, cut, join

if TYPE_CHECKING:
    from collections.abc import Callable, Collection, Sequence

    from libcst.metadata.base_provider import ProviderT

    from ordnung._internal.domain.member import Member
    from ordnung._internal.source.units import Section, SectionComments

type _Place = tuple[int, int]  # a line from 1 and a column from 0

_PRAGMA_SKIP = re.compile(r"#\s*ordnung:\s*skip\s*$")
_PRAGMA_SKIP_FILE = re.compile(rb"^\s*#\s*ordnung:\s*skip-file\s*$", re.MULTILINE)


class SourceError(Exception):
    """The source is no Python that libcst can read."""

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

    __slots__ = ("_module", "_read", "_source", "bodies")

    def __init__(
        self,
        source: bytes,
        module: libcst.Module | None,
        bodies: Sequence[_ReadBody],
    ) -> None:
        self._source = source
        self._module = module
        self._read = tuple(bodies)

        self.bodies = tuple(read.body for read in bodies)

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
        Raises `SourceError` for a source libcst cannot read.
        """
        if _PRAGMA_SKIP_FILE.search(source):
            return cls(source, None, ())

        try:
            parsed = libcst.parse_module(source)
        except libcst.ParserSyntaxError as error:
            raise SourceError(line=error.raw_line, column=error.raw_column, reason=error.message) from error

        wrapper = libcst.metadata.MetadataWrapper(parsed)
        reader = _Reader(section_comments=section_comments, target_version=target_version, registers=registers)
        wrapper.visit(reader)
        return cls(source, wrapper.module, reader.bodies)

    def rewritten(self, orders: Sequence[Sequence[int]]) -> bytes:
        """The source with the parts of each body in its order: indices of its `parts`, one order for each of `bodies`.

        Raises `UnexpectedChangeError` when the module written holds more than its parts moved: a bug of ordnung.
        """
        if self._module is None or all(list(order) == sorted(order) for order in orders):
            return self._source

        written = self._module.visit(_Writer(self._read, orders))
        if _code_lines(written.bytes) != _code_lines(self._source):  # pragma: no cover  # a bug
            raise UnexpectedChangeError

        libcst.parse_module(written.bytes)
        return written.bytes


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _ReadBody:
    """A body read, with its node as parsed and the units it was cut into, which writing it needs."""

    body: Body
    node: libcst.CSTNode
    units: list[Unit | Section]


class _Reader(libcst.CSTVisitor):  # noqa: WPS214 - the hooks of libcst and the metadata they read
    """Reads each body on the way out of it, so a class inside a body comes before the body."""

    METADATA_DEPENDENCIES: ClassVar[Collection[ProviderT]] = (  # noqa: WPS115 - the name libcst reads
        libcst.metadata.ScopeProvider,
        libcst.metadata.PositionProvider,
    )

    def __init__(
        self,
        *,
        section_comments: SectionComments,
        target_version: names.TargetVersion,
        registers: Callable[[Member], bool],
    ) -> None:
        super().__init__()

        self.bodies: list[_ReadBody] = []

        self._section_comments = section_comments
        self._registers = registers
        self._eager_annotations = not target_version.lazy_annotations

        self._classes: list[str] = []  # the names of the classes the visit is in, outermost first
        # each annotation read, where it is, and what it annotates: an assignment, or a function
        self._annotations: list[tuple[_Place, _Place, libcst.AnnAssign | libcst.FunctionDef]] = []

    @override
    def visit_ImportFrom(self, node: libcst.ImportFrom) -> bool:
        future = isinstance(node.module, libcst.Name) and node.module.value == "__future__"
        if future and not isinstance(node.names, libcst.ImportStar):
            self._eager_annotations = self._eager_annotations and all(
                alias.evaluated_name != "annotations" for alias in node.names
            )

        return False

    @override
    def visit_AnnAssign(self, node: libcst.AnnAssign) -> bool:
        self._annotated(node.annotation, node)
        return True

    @override
    def visit_FunctionDef(self, node: libcst.FunctionDef) -> bool:
        signature = node.params
        star = [signature.star_arg] if isinstance(signature.star_arg, libcst.Param) else []
        star += [] if signature.star_kwarg is None else [signature.star_kwarg]
        for parameter in (*signature.posonly_params, *signature.params, *star, *signature.kwonly_params):
            if parameter.annotation is not None:
                self._annotated(parameter.annotation, node)
        if node.returns is not None:
            self._annotated(node.returns, node)
        return True

    @override
    def visit_ClassDef(self, node: libcst.ClassDef) -> bool:
        self._classes.append(node.name.value)
        return True

    @override
    def leave_ClassDef(self, original_node: libcst.ClassDef) -> None:
        name = ".".join(self._classes)
        self._classes.pop()

        match original_node.body:
            case libcst.IndentedBlock(header=libcst.TrailingWhitespace(comment=libcst.Comment(value=comment))) if (
                _PRAGMA_SKIP.search(comment)
            ):
                return
            case libcst.IndentedBlock(body=statements):
                owner = Owner(
                    name=name,
                    line=self._position_of(original_node).line,
                    member=self._reader(frozenset()).read(original_node),
                )
                self._read_body(original_node, statements, owner)
            case _:
                return  # a class on one line

    @override
    def leave_Module(self, original_node: libcst.Module) -> None:
        if original_node.body:
            self._read_body(original_node, original_node.body, None)

    def _read_body(
        self,
        node: libcst.CSTNode,
        statements: Sequence[libcst.BaseStatement],
        owner: Owner | None,
    ) -> None:
        units = cut(statements, self._section_comments)
        reader = self._reader(frozenset(name for statement in statements for name in bound_names(statement)))

        scope = self.get_metadata(libcst.metadata.ScopeProvider, statements[0], None)
        if scope is None:  # pragma: no cover  # libcst gives each statement the scope it is in
            raise AssertionError(statements[0])

        needs = names.needs(
            units,
            scope,
            range_of=self._range_of,
            annotation_of=self._annotation_of,
            eager_annotations=self._eager_annotations,
            registers=lambda function: self._registers(reader.read(function)),
        )

        # shortcut: a method reads a member by `self` or `cls` as written, or by the name of its class
        class_name = None if owner is None else owner.name.rpartition(".")[2]
        owners = frozenset[str]() if class_name is None else frozenset(("self", "cls", class_name))
        reads = names.reads(units, scope, range_of=self._range_of, owners=owners)

        parts = tuple(self._part(units, index, reader) for index in range(len(units)))
        body = Body(owner=owner, parts=parts, needs=frozenset(needs), reads=frozenset(reads))
        self.bodies.append(_ReadBody(body=body, node=node, units=units))

    def _part(self, units: Sequence[Unit | Section], index: int, reader: MemberReader) -> Part:
        unit = units[index]
        if not isinstance(unit, Unit):
            below = units[index + 1]  # a section heads the unit right below it
            start = self._position_of(below.statements[0]) if isinstance(below, Unit) else None
            return Part(member=None, is_section=True, line=start.line if start else 0, column=0)

        start = self._position_of(unit.statements[0])
        member = None if unit.pinned else reader.read(unit.statements[0])
        return Part(member=member, is_section=False, line=start.line, column=start.column)

    def _reader(self, member_names: frozenset[str]) -> MemberReader:
        return MemberReader(
            qualified_names=self._qualified_names,
            member_names=member_names,
            assignments_are_fields=False,
        )

    def _annotated(self, annotation: libcst.Annotation, owner: libcst.AnnAssign | libcst.FunctionDef) -> None:
        code_range = self._range_of(annotation)
        start = (code_range.start.line, code_range.start.column)
        end = (code_range.end.line, code_range.end.column)
        bisect.insort(self._annotations, (start, end, owner), key=operator.itemgetter(0))

    def _annotation_of(self, node: libcst.CSTNode) -> libcst.AnnAssign | libcst.FunctionDef | None:
        """What the annotation a node is in annotates; `None` for a node in no annotation read."""
        code_range = self._range_of(node)
        start = (code_range.start.line, code_range.start.column)
        position = bisect.bisect_right(self._annotations, start, key=operator.itemgetter(0)) - 1
        if position < 0:  # pragma: no cover  # asked of a node in an annotation, which the visit read before
            return None
        _, end, owner = self._annotations[position]
        return owner if (code_range.end.line, code_range.end.column) <= end else None

    def _qualified_names(self, node: libcst.CSTNode) -> Collection[libcst.metadata.QualifiedName]:
        # the scope asked for the few nodes read, as `QualifiedNameProvider` would for each node of the module
        scope = self.get_metadata(libcst.metadata.ScopeProvider, node, None)
        return set() if scope is None else scope.get_qualified_names_for(node)

    def _position_of(self, node: libcst.CSTNode) -> libcst.metadata.CodePosition:
        return self._range_of(node).start

    def _range_of(self, node: libcst.CSTNode) -> libcst.metadata.CodeRange:
        code_range = self.get_metadata(libcst.metadata.PositionProvider, node, None)
        if code_range is None:  # pragma: no cover  # libcst gives each node its place
            raise AssertionError(node)
        return code_range


class _Writer(libcst.CSTTransformer):
    """Puts the parts of each body read in their order, by the node of the body as parsed."""

    def __init__(
        self,
        bodies: Sequence[_ReadBody],
        orders: Sequence[Sequence[int]],
    ) -> None:
        super().__init__()

        # by the node of a body as parsed: the units it was cut into, and their order
        self._orders = {read.node: (read.units, order) for read, order in zip(bodies, orders, strict=True)}

    @override
    def leave_ClassDef(self, original_node: libcst.ClassDef, updated_node: libcst.ClassDef) -> libcst.ClassDef:
        block = updated_node.body
        if original_node not in self._orders or not isinstance(block, libcst.IndentedBlock):
            return updated_node
        return updated_node.with_changes(body=block.with_changes(body=self._ordered(original_node, block.body)))

    @override
    def leave_Module(self, original_node: libcst.Module, updated_node: libcst.Module) -> libcst.Module:
        if original_node not in self._orders:  # pragma: no cover  # a module of no body is not written
            return updated_node
        return updated_node.with_changes(body=self._ordered(original_node, updated_node.body))

    def _ordered(
        self,
        original_node: libcst.CSTNode,
        statements: Sequence[libcst.BaseStatement],
    ) -> list[libcst.BaseStatement]:
        """The statements as changed inside, cut where the statements as parsed were, and put in their order."""
        units, order = self._orders[original_node]

        start = 0
        updated: list[Unit | Section] = []
        for unit in units:
            if isinstance(unit, Unit):
                size = len(unit.statements)
                unit = dataclasses.replace(unit, statements=tuple(statements[start : start + size]))  # noqa: PLW2901
                start += size
            updated.append(unit)

        return join(updated, order)


def _code_lines(source: bytes) -> list[bytes]:
    """The lines of a source that are not blank, sorted: what moving its parts leaves as it was."""
    return sorted(line for line in source.splitlines() if line.strip())
