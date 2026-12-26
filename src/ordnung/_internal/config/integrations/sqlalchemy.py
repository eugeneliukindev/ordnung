"""SQLAlchemy declarative columns and relationships."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.integrations.base import METHODS, BuiltinClassOrder
from ordnung._internal.config.schema import GroupConfig, MatchConfig
from ordnung._internal.domain.roles import FieldSemantics

if TYPE_CHECKING:
    from ordnung._internal.domain.member import Member

_COLUMNS = frozenset(
    (
        "sqlalchemy.Column",
        "sqlalchemy.schema.Column",
        "sqlalchemy.orm.mapped_column",
        "sqlalchemy.orm.column_property",
        "sqlalchemy.orm.composite",
        "sqlalchemy.orm.synonym",
    )
)


def _is_column(member: Member) -> bool:
    return member.value in _COLUMNS or (member.annotation.name == "sqlalchemy.orm.Mapped" and not member.has_default)


SQLALCHEMY = BuiltinClassOrder(
    semantics=FieldSemantics(_is_column),
    # Base can refer to an unrelated project class. Require explicit selection.
    recognize_model=False,
    alternatives=(MatchConfig(decorator=("*.mapped", "*.mapped_as_dataclass")),),
    match=MatchConfig(
        base=(
            "sqlalchemy.orm.DeclarativeBase",
            "sqlalchemy.orm.DeclarativeBaseNoMeta",
            "sqlalchemy.orm.MappedAsDataclass",
            "Base",
            "*.Base",
        ),
    ),
    groups={
        "column": GroupConfig(kind=("field",)),
        "relationship": GroupConfig(
            value=("sqlalchemy.orm.relationship", "sqlalchemy.ext.associationproxy.association_proxy")
        ),
        "declared-attribute": GroupConfig(decorator=("sqlalchemy.orm.declared_attr", "sqlalchemy.orm.declared_attr.*")),
        "validator": GroupConfig(decorator=("sqlalchemy.orm.validates",)),
        "hybrid": GroupConfig(
            decorator=(
                "sqlalchemy.ext.hybrid.hybrid_property",
                "sqlalchemy.ext.hybrid.hybrid_method",
                "*.inplace.*",
            )
        ),
    },
    order=(
        "docstring",
        "dunder-variable",
        "constant",
        "column",
        "relationship",
        "class-variable",
        "attribute",
        "nested-class",
        "declared-attribute",
        "validator",
        "hybrid",
        *METHODS,
    ),
)
