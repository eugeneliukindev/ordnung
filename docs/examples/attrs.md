# attrs

The `attrs` order recognizes `attrs.field()` and `attr.ib()`, validators and default factories.
With `@attrs.define`, ordnung also treats `size: int = 0` as a field. With `@attr.s`,
the same declaration goes to `class-variable` unless you set `auto_attribs=True`.
An explicit `auto_attribs=False` keeps field detection limited to factories.

Save this as `orders.py` and run `ordnung groups orders.py`.

```python
from abc import abstractmethod
from typing import ClassVar

import attrs


@attrs.define
class Order:  # class - uses the attrs order
    """An order for one customer."""  # docstring - describes the order

    __match_args__ = ("number",)  # dunder-variable - pattern matching

    LIMIT: ClassVar[int] = 100  # constant - shared limit

    count: ClassVar[int] = 0  # class-variable - shared counter

    number: int = attrs.field()  # field - supplied by the caller

    class Options: ...  # nested-class - internal options

    def __attrs_pre_init__(self): ...  # name:__attrs_pre_init__ - before initialization

    def __attrs_post_init__(self): ...  # name:__attrs_post_init__ - after initialization

    @number.validator
    def check(self, attribute, value): ...  # validator - validates a field

    @number.default
    def default_number(self): ...  # default - supplies a value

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
