"""Built-in class orders in model recognition priority order."""

from __future__ import annotations

__all__ = ("BUILTIN_ORDERS", "DATA_ORDER", "BuiltinOrder")

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING

from ordnung._internal.integrations.attrs import ATTRS
from ordnung._internal.integrations.base import DATA_ORDER, Integration
from ordnung._internal.integrations.dataclass import DATACLASS
from ordnung._internal.integrations.django import DJANGO
from ordnung._internal.integrations.drf import DRF
from ordnung._internal.integrations.enumeration import ENUM
from ordnung._internal.integrations.msgspec_struct import MSGSPEC
from ordnung._internal.integrations.pydantic import PYDANTIC
from ordnung._internal.integrations.pytest import PYTEST
from ordnung._internal.integrations.sqlalchemy import SQLALCHEMY
from ordnung._internal.integrations.sqlmodel import SQLMODEL
from ordnung._internal.integrations.unittest import UNITTEST

if TYPE_CHECKING:
    from collections.abc import Mapping


class BuiltinOrder(StrEnum):
    """Names of the built-in class orders available to rules and automatic selection."""

    ATTRS = "attrs"
    DATACLASS = "dataclass"
    DJANGO = "django"
    DRF = "drf"
    MSGSPEC = "msgspec"
    SQLMODEL = "sqlmodel"
    PYTEST = "pytest"
    ENUM = "enum"
    PYDANTIC = "pydantic"
    SQLALCHEMY = "sqlalchemy"
    UNITTEST = "unittest"


BUILTIN_ORDERS: Mapping[str, Integration] = MappingProxyType(  # noqa: WPS483 - support Python 3.12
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
