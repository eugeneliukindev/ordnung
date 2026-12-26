"""Built-in class orders in model recognition priority order."""

from __future__ import annotations

__all__ = ("BUILTIN_ORDERS", "DATA_ORDER")

from types import MappingProxyType
from typing import TYPE_CHECKING

from ordnung._internal.config.integrations.base import DATA_ORDER, BuiltinClassOrder
from ordnung._internal.config.integrations.django import DJANGO, DRF
from ordnung._internal.config.integrations.enumeration import ENUM
from ordnung._internal.config.integrations.pydantic import PYDANTIC, SQLMODEL
from ordnung._internal.config.integrations.records import ATTRS, DATACLASS, MSGSPEC
from ordnung._internal.config.integrations.sqlalchemy import SQLALCHEMY
from ordnung._internal.config.integrations.testing import PYTEST, UNITTEST
from ordnung._internal.domain.member import BuiltinOrder

if TYPE_CHECKING:
    from collections.abc import Mapping

BUILTIN_ORDERS: Mapping[str, BuiltinClassOrder] = MappingProxyType(  # noqa: WPS483 - support Python 3.12
    {
        BuiltinOrder.ENUM: ENUM,
        BuiltinOrder.UNITTEST: UNITTEST,
        BuiltinOrder.PYTEST: PYTEST,
        BuiltinOrder.PYDANTIC: PYDANTIC,
        BuiltinOrder.DJANGO: DJANGO,
        BuiltinOrder.DRF: DRF,
        BuiltinOrder.ATTRS: ATTRS,
        BuiltinOrder.DATACLASS: DATACLASS,
        BuiltinOrder.MSGSPEC: MSGSPEC,
        BuiltinOrder.SQLMODEL: SQLMODEL,
        BuiltinOrder.SQLALCHEMY: SQLALCHEMY,
    }
)
