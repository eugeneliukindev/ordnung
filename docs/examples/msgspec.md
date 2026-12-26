# msgspec

A `msgspec.Struct` base selects `msgspec` and uses `class.order` by default.
Fields share the `attribute` position unless you list `field` separately.
Use `__post_init__` for checks after construction.

Save this as `orders.py` and run `ordnung groups orders.py`.

```python
from abc import abstractmethod
from typing import ClassVar

import msgspec


class Order(msgspec.Struct):  # class - uses the msgspec order
    """An order for one customer."""  # docstring - describes the order

    __test__ = False  # dunder-variable - pytest collection flag

    LIMIT: ClassVar[int] = 100  # constant - shared limit

    count: ClassVar[int] = 0  # class-variable - shared counter

    number: int  # attribute - field in the general attribute group

    class Options: ...  # nested-class - internal options

    def __post_init__(self): ...  # name:__post_init__ - runs after initialization

    @classmethod
    def sample(cls): ...  # classmethod - example order

    @staticmethod
    def parse(text): ...  # staticmethod - independent helper

    @abstractmethod
    def validate(self): ...  # abstract-method - subclass hook

    @property
    def label(self): ...  # property - display name

    def submit(self): ...  # method - public operation

    def __str__(self): ...  # dunder-method - string representation

    def _check(self): ...  # private-method - internal check

    def __reset(self): ...  # mangled-method - class-specific helper

    type Identifier = int  # * - other declarations
```
