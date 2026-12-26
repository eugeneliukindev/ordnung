# Dataclasses

The decorator selects `dataclass`. It uses `class.order` unless you define a separate dataclass order.
A field can have a default or even `field(init=False)`. A shared counter annotated with
`ClassVar` stays out of the generated constructor.

| Declaration | Declaration kind | Effect on a generated constructor |
| --- | --- | --- |
| `name: str` | `field` | Required parameter |
| `age: int = 18` | `field` | Optional parameter |
| `tags: list = field(init=False)` | `field` | No parameter |
| `count: ClassVar[int] = 0` | `class-variable` | No parameter |
| `token: InitVar[str]` | `attribute` | Input passed to `__post_init__` |
| `_: KW_ONLY` | `attribute` | Following fields are keyword-only |

Each row stands alone. The default class order groups `field` under `attribute`.
To separate them, [list both groups](../tutorial/order.md#attributes-and-fields). [Declaration order](../advanced/safety.md#declaration-order) still applies.
For dataclasses, ordnung checks the outer annotation. For instance, `Annotated[ClassVar[int], "tag"]`
is classified as a field. With `from __future__ import annotations`, adding quotes around
`"ClassVar[int]"` can also turn a shared variable into a field.

The example below lists constructor methods explicitly so you can inspect their groups.
A dataclass with its own `__init__` must call `__post_init__` itself if needed.

Save this as `orders.py` and run `ordnung groups orders.py`.

```python
from abc import abstractmethod
from dataclasses import dataclass
from typing import ClassVar


@dataclass
class Order:  # class - uses the dataclass order
    """An order for one customer."""  # docstring - describes the order

    __match_args__ = ("number",)  # dunder-variable - pattern matching

    LIMIT: ClassVar[int] = 100  # constant - shared limit

    count: ClassVar[int] = 0  # class-variable - shared counter

    number: int  # attribute - field in the general attribute group

    class Options: ...  # nested-class - internal options

    def __new__(cls, *args): ...  # name:__new__ - allocates the instance

    def __init__(self, number): ...  # name:__init__ - initializes it

    def __post_init__(self): ...  # name:__post_init__ - post-initialization hook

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
