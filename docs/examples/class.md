# Class group reference

Use [`class.order`](../reference/configuration.md#class-order) to arrange declarations inside a class. The
[most specific listed group](../tutorial/built-in-groups.md#when-several-groups-match) wins among built-in kinds.
See the [hierarchy](#class-groups) or [inspect a complete file](#annotated-example).
Look up names such as `column` or `validator` in [Framework groups](../reference/framework-groups.md).

## Group lookup

<div class="reference-lookup" data-filter="Filter groups" markdown>

### `method`

| Group | Matches | Name variants |
| --- | --- | --- |
| `method` | Instance methods and all method subgroups | `private-method`, `mangled-method` |
| `property` | `@property` with its setter and deleter, `@cached_property` | `private-property`, `mangled-property` |
| `classmethod` | `@classmethod` | `private-classmethod`, `mangled-classmethod` |
| `staticmethod` | `@staticmethod` | `private-staticmethod`, `mangled-staticmethod` |
| `abstract-method` | `@abstractmethod` | `private-abstract-method`, `mangled-abstract-method` |
| `method-alias` | `__radd__ = __add__` referring to another method | `private-method-alias`, `mangled-method-alias` |
| `fixture` | `@pytest.fixture` or `@pytest_asyncio.fixture` |  |
| `test` | `test*`, as pytest and unittest find them |  |
| `override` | `@override` on a method | `private-override`, `mangled-override` |
| `deprecated` | `@deprecated(...)` of `warnings`, `typing_extensions` and the like | `private-deprecated`, `mangled-deprecated` |
| `sunder-method` | Single leading and trailing underscores, such as `_missing_` or `_generate_next_value_` |  |
| `dunder-method` | `__x__` |  |

#### `method` -> `dunder-method`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `initialization` | `__new__`, `__init__`, `__post_init__` |  |
| `representation` | `__repr__`, `__str__`, `__format__`, `__bytes__` |  |
| `comparison` | `__eq__`, `__ne__`, `__lt__`, `__le__`, `__gt__`, `__ge__`, `__hash__` |  |
| `conversion` | `__bool__`, `__int__`, `__float__`, `__complex__`, `__index__`, `__round__`, `__trunc__`, `__floor__`, `__ceil__` |  |
| `operator` | `__add__`, `__sub__`, `__mul__`, ... with `__r*__` and `__i*__`, `__neg__`, ... |  |
| `container` | `__len__`, `__length_hint__`, `__iter__`, `__reversed__`, `__contains__`, `__getitem__`, `__setitem__`, `__delitem__`, `__missing__` |  |
| `context-manager` | `__enter__`, `__exit__`, `__aenter__`, `__aexit__` |  |
| `async-protocol` | `__aiter__`, `__anext__`, `__await__` |  |
| `attribute-access` | `__getattr__`, `__getattribute__`, `__setattr__`, `__delattr__`, `__dir__` |  |
| `descriptor` | `__get__`, `__set__`, `__delete__`, `__set_name__` |  |
| `pickling` | `__getstate__`, `__setstate__`, `__getnewargs__`, `__getnewargs_ex__`, `__reduce__`, `__reduce_ex__`, `__copy__`, `__deepcopy__` |  |

### `attribute`

Use `attribute` to keep declarations together. List a child group for a separate position.
[Compare the same declaration](../tutorial/order.md#attributes-and-fields) in a regular class
and a dataclass. Model fields and enum members take precedence over uppercase constant detection.
If you omit their subgroups, they can appear under `attribute` in the report.

| Group | Matches | Name variants |
| --- | --- | --- |
| `attribute` | Class attributes, including ordinary `count = 0` and `age: int = 18` | `private-attribute`, `mangled-attribute` |
| `field` | Model fields, including dataclass parameters and recognized field factories | `private-field`, `mangled-field` |
| `enum-member` | Values declared in an enumeration | |
| `class-variable` | Explicit `ClassVar` and plain assignments in dataclasses, attrs classes and msgspec structs, unless another rule takes priority | `private-class-variable`, `mangled-class-variable` |
| `constant` | Uppercase names or `Final` outside model fields, enum members and special names | `private-constant`, `mangled-constant` |
| `dunder-variable` | `__slots__`, `__match_args__`, `__hash__ = None` |  |

#### `attribute` -> `dunder-variable`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `sunder-variable` | Single leading and trailing underscores, such as `_ignore_` or `_order_` |  |

### `docstring` and `nested-class`

| Group | Matches | Name variants |
| --- | --- | --- |
| `docstring` | the docstring of the class |  |
| `nested-class` | a class inside, such as `Meta` or `Config` | `private-nested-class`, `mangled-nested-class` |

</div>

## Group hierarchy { #class-groups }

??? example "Show the full class tree"

    ```text
    class
    |-- docstring
    |-- attribute
    |   |-- private-attribute
    |   |   +-- mangled-attribute
    |   |-- field
    |   |   +-- private-field
    |   |       +-- mangled-field
    |   |-- enum-member
    |   |-- class-variable
    |   |   +-- private-class-variable
    |   |       +-- mangled-class-variable
    |   |-- dunder-variable
    |   |   +-- sunder-variable
    |   +-- constant
    |       +-- private-constant
    |           +-- mangled-constant
    |-- nested-class
    |   +-- private-nested-class
    |       +-- mangled-nested-class
    +-- method
        |-- dunder-method
        |   |-- initialization
        |   |-- representation
        |   |-- comparison
        |   |-- conversion
        |   |-- operator
        |   |-- container
        |   |-- context-manager
        |   |-- async-protocol
        |   |-- attribute-access
        |   |-- descriptor
        |   +-- pickling
        |-- sunder-method
        |-- property
        |   +-- private-property
        |       +-- mangled-property
        |-- classmethod
        |   +-- private-classmethod
        |       +-- mangled-classmethod
        |-- staticmethod
        |   +-- private-staticmethod
        |       +-- mangled-staticmethod
        |-- abstract-method
        |   +-- private-abstract-method
        |       +-- mangled-abstract-method
        |-- method-alias
        |   +-- private-method-alias
        |       +-- mangled-method-alias
        |-- fixture
        |-- test
        |-- override
        |   +-- private-override
        |       +-- mangled-override
        |-- deprecated
        |   +-- private-deprecated
        |       +-- mangled-deprecated
        +-- private-method
            +-- mangled-method
    ```

## Preset groups

The [cce preset](../reference/presets.md#cce) supplies two extra groups.

- `meta` selects the nested `class Meta`.
- `relation-field` matches `*ForeignKey`, `*ManyToManyField`, `*OneToOneField` or `*GenericRelation`.

## Annotated example

In `Order`, compare `LIMIT` (constant), `created` (class variable) and `number` (ordinary attribute).
In `Address`, the dataclass decorator makes `city` a field.

The [configuration](#configuration) lists private variants separately. In the
[default order](../tutorial/order.md#private-names), `Order.number`, `_items` and `__note`
all stay in `attribute`.

Save the example as `orders.py` and the configuration as `ordnung.toml`. Run `ordnung groups orders.py`.

### orders.py

```python { .copy }
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import ClassVar, override
from warnings import deprecated

import pytest


class OrderStore(ABC):  # abstract-class - a base with required operations
    @abstractmethod
    def load(self, key): ...  # abstract-method - subclasses must supply this operation

    @abstractmethod
    def _read(self): ...  # private-abstract-method - required internal hook

    @abstractmethod
    def __open(self): ...  # mangled-abstract-method - the actual name is _OrderStore__open


class Status(Enum):
    OPEN = 1  # enum-member - a member of the enumeration


class Order:  # class - an ordinary class at module level
    """A buyer's order."""  # docstring - describes the class

    __match_args__ = ("number",)  # dunder-variable - controls positional pattern matching

    _settings_ = {}  # sunder-variable - one underscore on each side

    LIMIT = 100  # constant - a class-wide limit by convention
    _STEP = 5  # private-constant - internal class constant
    __CAP = 500  # mangled-constant - stored under _Order__CAP

    created: ClassVar[int] = 0  # class-variable - one counter shared by instances
    _cache: ClassVar[dict] = {}  # private-class-variable - internal shared dictionary
    __index: ClassVar[dict] = {}  # mangled-class-variable - class state named _Order__index

    number: int  # attribute - ordinary annotation
    _items: list[str]  # private-attribute - internal instance data
    __note: str  # mangled-attribute - instance data named _Order__note

    class Line: ...  # nested-class - a class inside Order

    class _Draft: ...  # private-nested-class - internal nested class

    class __State: ...  # mangled-nested-class - nested class named _Order__State

    @classmethod
    def empty(cls): ...  # classmethod - receives the class as cls

    @classmethod
    def _restore(cls): ...  # private-classmethod - internal factory

    @classmethod
    def __build(cls): ...  # mangled-classmethod - factory named _Order__build

    @property
    def total(self): ...  # property - read as order.total

    @property
    def _subtotal(self): ...  # private-property - internal computed attribute

    @property
    def __tax(self): ...  # mangled-property - computed attribute named _Order__tax

    def add(self, item): ...  # method - an operation on one instance
    def _check(self): ...  # private-method - internal helper
    def __reset(self): ...  # mangled-method - helper named _Order__reset

    append = add  # method-alias - another name for a method of the class
    _validate = _check  # private-method-alias - internal alias
    __clear = __reset  # mangled-method-alias - alias named _Order__clear

    @staticmethod
    def parse(text): ...  # staticmethod - receives neither self nor cls

    @staticmethod
    def _trim(text): ...  # private-staticmethod - internal utility

    @staticmethod
    def __split(text): ...  # mangled-staticmethod - utility named _Order__split

    def _normalize_(self): ...  # sunder-method - one underscore on each side


@dataclass
class Address:
    city: str  # field - dataclass constructor parameter
    _line: str  # private-field - internal field
    __state: str  # mangled-field - name-mangled field


class OrderView(Order):  # class - a subclass with explicit overrides
    @override
    def add(self, item): ...  # override - explicitly replaces a base method

    @override
    def _check(self): ...  # private-override - explicit override of an internal method

    @override
    def __reset(self): ...  # mangled-override - recognized by decorator and spelling only

    @deprecated("Use add")
    def insert(self, item): ...  # deprecated - method marked for retirement

    @deprecated("Use _check")
    def _verify(self): ...  # private-deprecated - deprecated internal method

    @deprecated("Use add")
    def __insert(self, item): ...  # mangled-deprecated - deprecated name _OrderView__insert


class OrderCollection:  # class - a collection of special method signatures
    def __call__(self): ...  # dunder-method - lets you call the instance as collection()

    def __init_subclass__(cls): ...  # dunder-method - runs on the parent when a subclass is defined

    def __new__(cls): ...  # initialization - creates an instance
    def __init__(self): ...  # initialization - initializes an instance
    def __post_init__(self): ...  # initialization - hook called by a generated dataclass initializer

    def __repr__(self): ...  # representation - supplies repr(collection)

    def __eq__(self, other): ...  # comparison - implements equality

    def __bool__(self): ...  # conversion - supplies bool(collection)

    def __add__(self, other): ...  # operator - implements addition

    def __len__(self): ...  # container - supplies len(collection)

    def __enter__(self): ...  # context-manager - enters a with block
    def __exit__(self, *exc): ...  # context-manager - leaves a with block

    def __await__(self): ...  # async-protocol - implements await collection
    def __aiter__(self): ...  # async-protocol - starts asynchronous iteration

    def __getattr__(self, name): ...  # attribute-access - handles a missing attribute

    def __set_name__(self, owner, name): ...  # descriptor - learns the attribute name

    def __getstate__(self): ...  # pickling - supplies state for serialization


class OrderChecks:  # class - shows test groups in an ordinary class
    @pytest.fixture
    def order(self): ...  # fixture - provides an order for tests

    def test_submit(self, order): ...  # test - a method with a test prefix


class OrderTask:  # class - has its own order in the example config
    order: Order  # attribute - public instance data

    def __new__(cls, order): ...  # name:__new__ - selected by exact name
    def __init__(self, order): ...  # name:__init__ - selected by exact name

    def submit(self): ...  # method - public operation

    def __call__(self): ...  # dunder-method - called as task()

    def __await__(self): ...  # dunder-method - awaited as await task

    _attempts: int  # private - internal field

    def _retry(self): ...  # private - internal method

    __token: str  # mangled - field named _OrderTask__token

    def __clear(self): ...  # mangled - method named _OrderTask__clear
```

### Reading the result

- `Order` uses `private-attribute` and `mangled-attribute`. `Address` uses `private-field` and `mangled-field`.
  The rule for `OrderTask` collects attributes and methods by visibility using `private` and `mangled`.
- `OrderCollection` shows subgroups of `dunder-method`. The example puts each role in a separate block.
- `OrderView.__reset` illustrates the `mangled-override` classification by decorator and spelling only.
  Python gives `__reset` different names in the base and subclass. Use `_reset` for an overridable hook.
- `OrderChecks` illustrates `fixture` and `test` in a general class order. See [pytest](pytest.md)
  for a class named `TestOrder` with the pytest order enabled.

For name variants and fallbacks, see [Private names](../tutorial/order.md#private-names).

### Configuration

```toml { .copy }
[class]
builtin = []
order = [
    "docstring", "dunder-variable", "sunder-variable",

    "constant", "private-constant", "mangled-constant",

    "class-variable", "private-class-variable", "mangled-class-variable",

    "attribute", "private-attribute", "mangled-attribute",
    "field", "private-field", "mangled-field",
    "enum-member",

    "nested-class", "private-nested-class", "mangled-nested-class",

    "classmethod", "private-classmethod", "mangled-classmethod",
    "abstract-method", "private-abstract-method", "mangled-abstract-method",
    "property", "private-property", "mangled-property",
    "method", "private-method", "mangled-method",

    "method-alias", "private-method-alias", "mangled-method-alias",

    "staticmethod", "private-staticmethod", "mangled-staticmethod",

    "override", "private-override", "mangled-override",
    "deprecated", "private-deprecated", "mangled-deprecated",

    "sunder-method", "dunder-method", "initialization", "representation", "comparison",
    "conversion", "operator", "container", "context-manager", "async-protocol",
    "attribute-access", "descriptor", "pickling",

    "fixture", "test", "*",
]

[class.orders.task]
order = [
    "attribute", "name:__new__", "name:__init__", "name:__post_init__",
    "method", "dunder-method", "*", "private", "mangled",
]

[[class.rules]]
match = { name = ["OrderTask"] }
use = "task"
```
