"""Resolve type markers and local base classes without importing user code."""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from ordnung._internal.domain.member import Annotation

if TYPE_CHECKING:
    from collections.abc import Callable

    from ordnung._internal.source.scopes import Scopes


class Declarations:
    """Track only unambiguous declarations at module scope, in source order."""

    __slots__ = ("aliases", "bases")

    def __init__(self, module: ast.Module, scopes: Scopes) -> None:
        self.aliases: dict[str, str] = {}
        self.bases: dict[str, frozenset[str]] = {}

        for node in module.body:
            if isinstance(node, ast.ClassDef) and len(scopes.module.bindings[node.name]) == 1:
                direct = {
                    name
                    for base in node.bases
                    for name in scopes.qualified_names(base, scopes.module, line=node.lineno)
                }
                self.bases[node.name] = frozenset(direct).union(*(self.bases.get(name, ()) for name in direct))
            elif isinstance(node, ast.Assign):
                self._alias(node, scopes)

    def _alias(self, node: ast.Assign, scopes: Scopes) -> None:
        if len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            return
        if not isinstance(node.value, ast.Name | ast.Attribute):
            return

        name = node.targets[0].id
        names = scopes.qualified_names(node.value, scopes.module, line=node.lineno)
        if len(names) == 1 and len(scopes.module.bindings[name]) == 1:
            self.aliases[name] = self.aliases.get(names[0], names[0])


def read_annotation(node: ast.expr, resolve: Callable[[ast.expr, int], str], *, postponed: bool) -> Annotation:
    """Read only the type position of Annotated. Metadata never changes the declaration kind."""
    line = node.lineno
    quoted = False
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        quoted = True
        try:
            node = ast.parse(node.value.strip(), mode="eval").body
        except SyntaxError:
            return Annotation()

    outer = resolve(node, line)
    inner = outer
    while isinstance(node, ast.Subscript) and inner in {"typing.Annotated", "typing_extensions.Annotated"}:
        node = node.slice.elts[0] if isinstance(node.slice, ast.Tuple) and node.slice.elts else node.slice
        inner = resolve(node, line)
    return Annotation(outer, inner, postponed_string=quoted and postponed)


def auto_attribs(decorators: list[ast.expr]) -> bool | None:
    """Read an explicit boolean field mode from an attrs decorator."""
    keywords = (option for call in decorators if isinstance(call, ast.Call) for option in call.keywords)
    for keyword in keywords:
        if keyword.arg == "auto_attribs" and isinstance(keyword.value, ast.Constant):
            return bool(keyword.value.value)
    return None
