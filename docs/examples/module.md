# Module group reference

Use [`module.order`](../reference/configuration.md#order) to arrange top-level declarations. The
[most specific listed group](../tutorial/built-in-groups.md#when-several-groups-match) wins among built-in kinds.
See the [hierarchy](#module-groups) or [inspect a complete file](#annotated-example).

## Group lookup

<div class="reference-lookup" data-filter="Filter groups" markdown>

### `import`

| Group | Matches | Name variants |
| --- | --- | --- |
| `import` | imports, and an `if` or a `try` of imports only |  |
| `future-import` | `from __future__ import ...` |  |
| `type-checking` | `if TYPE_CHECKING:` |  |

### `variable`

| Group | Matches | Name variants |
| --- | --- | --- |
| `variable` | Module assignments such as `cache = {}` | `private-variable` |
| `dunder-variable` | `__all__`, `__version__`, `__author__` |  |
| `type-alias` | `type X = ...`, `X: TypeAlias = ...`, `X = Union[...]` and the like | `private-type-alias` |
| `constant` | `UPPER_CASE` or `Final` | `private-constant` |
| `alias` | `parse = _parse` referring to another module definition | `private-alias` |
| `logger` | `logging.getLogger(...)`, `structlog.get_logger(...)` | `private-logger` |
| `app` | `FastAPI()`, `APIRouter()`, `Flask()`, `Blueprint()`, `Starlette()`, `Litestar()`, `Celery()`, `typer.Typer()` and the like | `private-app` |

#### `variable` -> `type-alias`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `type-parameter` | `TypeVar`, `ParamSpec`, `TypeVarTuple` | `private-type-parameter` |
| `new-type` | `X = NewType("X", int)` | `private-new-type` |

### `class`

| Group | Matches | Name variants |
| --- | --- | --- |
| `class` | Class definitions, including the specialized kinds below | `private-class` |
| `protocol` | a subclass of `Protocol` | `private-protocol` |
| `enum` | A subclass of `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag` | `private-enum` |
| `exception` | a base matching `*Error`, `*Exception` or `*Warning` | `private-exception` |
| `typed-dict` | a subclass of `TypedDict`, `X = TypedDict("X", {...})` | `private-typed-dict` |
| `named-tuple` | a subclass of `NamedTuple`, `X = namedtuple("X", ...)` | `private-named-tuple` |
| `dataclass` | `@dataclass`, `@attrs.define` and the like | `private-dataclass` |
| `abstract-class` | a subclass of `ABC`, or of `metaclass=ABCMeta` | `private-abstract-class` |
| `metaclass` | a subclass of `type`, `ABCMeta` or `EnumType` | `private-metaclass` |

### `function`

| Group | Matches | Name variants |
| --- | --- | --- |
| `function` | functions, sync and async | `private-function` |
| `dunder-function` | a function named `__x__`, such as `__getattr__` or `__dir__` |  |
| `fixture` | `@pytest.fixture` or `@pytest_asyncio.fixture` |  |
| `test` | `test*`, as pytest finds them |  |
| `endpoint` | `@app.get(...)`, `@router.post(...)`, `@app.route(...)`, `@click.command()`, `@app.task`, `@plugin.hookimpl` and the like | `private-endpoint` |
| `deprecated` | `@deprecated(...)` of `warnings`, `typing_extensions` and the like | `private-deprecated` |

### `docstring` and `main-block`

| Group | Matches | Name variants |
| --- | --- | --- |
| `docstring` | the docstring of the module |  |
| `main-block` | `if __name__ == "__main__":` |  |

</div>

## Group hierarchy { #module-groups }

??? example "Show the full module tree"

    ```text
    module
    |-- docstring
    |-- import
    |   |-- future-import
    |   +-- type-checking
    |-- variable
    |   |-- dunder-variable
    |   |-- type-alias
    |   |   |-- type-parameter
    |   |   |   +-- private-type-parameter
    |   |   |-- new-type
    |   |   |   +-- private-new-type
    |   |   +-- private-type-alias
    |   |-- constant
    |   |   +-- private-constant
    |   |-- alias
    |   |   +-- private-alias
    |   |-- logger
    |   |   +-- private-logger
    |   |-- app
    |   |   +-- private-app
    |   +-- private-variable
    |-- class
    |   |-- protocol
    |   |   +-- private-protocol
    |   |-- enum
    |   |   +-- private-enum
    |   |-- exception
    |   |   +-- private-exception
    |   |-- typed-dict
    |   |   +-- private-typed-dict
    |   |-- named-tuple
    |   |   +-- private-named-tuple
    |   |-- dataclass
    |   |   +-- private-dataclass
    |   |-- abstract-class
    |   |   +-- private-abstract-class
    |   |-- metaclass
    |   |   +-- private-metaclass
    |   +-- private-class
    |-- function
    |   |-- dunder-function
    |   |-- fixture
    |   |-- test
    |   |-- endpoint
    |   |   +-- private-endpoint
    |   |-- deprecated
    |   |   +-- private-deprecated
    |   +-- private-function
    +-- main-block
    ```

For the order inside each class, see [Class](class.md). For example, `Status` belongs to `enum`
at module level and its members follow the [Enum order](enum.md).

## Annotated example

A module groups top-level statements. Compare `MAX_LINES`, `orders` and `registry`. The first is a
constant, the second creates a dictionary and the third gives that dictionary another name.

Save the example as `shop.py` and the [configuration](#configuration) as `ordnung.toml`.
Run `ordnung groups shop.py`. The configuration names every subgroup to make it visible in the output.

### shop.py

```python { .copy }
"""Orders and their storage."""  # docstring - describes the module

from __future__ import annotations  # future-import - enables a language feature

__all__ = ["Order", "Status"]  # dunder-variable - declares the public exports

import logging  # import - brings a module or name into scope
from abc import ABC
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, NamedTuple, NewType, Protocol, TypedDict, TypeVar
from warnings import deprecated

import pytest
from fastapi import FastAPI

if TYPE_CHECKING:  # type-checking - imports needed only by type checkers
    from decimal import Decimal

logger = logging.getLogger(__name__)  # logger - the module's logger
_audit = logging.getLogger("audit")  # private-logger - internal logger

T = TypeVar("T")  # type-parameter - a generic type parameter
_Row = TypeVar("_Row")  # private-type-parameter - internal type parameter

type Price = Decimal  # type-alias - another name for an existing type
type _Key = tuple[int, str]  # private-type-alias - internal type abbreviation

OrderId = NewType("OrderId", int)  # new-type - distinct ID type for type checkers
_BatchId = NewType("_BatchId", int)  # private-new-type - internal ID type

MAX_LINES = 100  # constant - a module-wide limit
_RETRIES = 3  # private-constant - an internal limit

orders = {}  # variable - mutable module state
_pending = []  # private-variable - internal module state

registry = orders  # alias - another name for an existing module member
_queue = _pending  # private-alias - an internal second name

app = FastAPI()  # app - application instance
_admin = FastAPI()  # private-app - internal application instance


class Readable(Protocol): ...  # protocol - describes a structural interface


class _Writable(Protocol): ...  # private-protocol - internal interface


class OrderStore(ABC): ...  # abstract-class - an abstract base class


class _Backend(ABC): ...  # private-abstract-class - internal abstract base


class OrderError(Exception): ...  # exception - application error


class _RetryError(OrderError): ...  # private-exception - internal error


class Status(Enum): ...  # enum - a finite set of named values


class _Phase(Enum): ...  # private-enum - internal enumeration


class Payload(TypedDict): ...  # typed-dict - describes the keys of a dictionary


class _Patch(TypedDict): ...  # private-typed-dict - internal dictionary shape


class Pair(NamedTuple): ...  # named-tuple - a tuple with named fields


class _Cursor(NamedTuple): ...  # private-named-tuple - internal named tuple


@dataclass
class Receipt: ...  # dataclass - a class decorated with dataclass


@dataclass
class _Snapshot: ...  # private-dataclass - internal dataclass


class Registry(type): ...  # metaclass - creates classes


class _Registry(type): ...  # private-metaclass - internal metaclass


class Order: ...  # class - an ordinary class at module level


class _Draft: ...  # private-class - internal module class


def submit(order): ...  # function - public module function


def _validate(order): ...  # private-function - internal module helper


def __dir__(): ...  # dunder-function - supplies the module's names for dir()


@pytest.fixture
def order(): ...  # fixture - module-level pytest fixture


def test_order(order): ...  # test - module-level test


@app.get("/orders")
def list_orders(): ...  # endpoint - a decorated route handler


@_admin.get("/orders")
def _list_orders(): ...  # private-endpoint - internal handler name


@deprecated("Use submit")
def send(order): ...  # deprecated - module function marked for retirement


@deprecated("Use _validate")
def _check(order): ...  # private-deprecated - deprecated internal function


if __name__ == "__main__":  # main-block - runs when executing this file directly
    ...
```

### Configuration

```toml { .copy }
[module]
order = [
    "docstring", "future-import", "dunder-variable", "import", "type-checking",

    "logger", "private-logger",

    "type-parameter", "private-type-parameter",
    "type-alias", "private-type-alias",
    "new-type", "private-new-type",

    "constant", "private-constant",
    "variable", "private-variable",

    "alias", "private-alias",

    "app", "private-app",

    "protocol", "private-protocol",
    "abstract-class", "private-abstract-class",
    "exception", "private-exception",
    "enum", "private-enum",
    "typed-dict", "private-typed-dict",
    "named-tuple", "private-named-tuple",
    "dataclass", "private-dataclass",
    "metaclass", "private-metaclass",
    "class", "private-class",

    "function", "private-function",
    "dunder-function",
    "fixture", "test",
    "endpoint", "private-endpoint",
    "deprecated", "private-deprecated",

    "*", "main-block",
]
```
