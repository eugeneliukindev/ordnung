# Dataclasses

Keep constructor fields together and place initialization hooks before ordinary methods.

[Added in 0.6](../help/changelog.md#06){ .availability } **Enabled by default**

## Detection

The decorator `@dataclasses.dataclass` or `@pydantic.dataclasses.dataclass` selects this order.
An imported alias such as `@dataclass` works too.

## Configuration

The `ordnung` preset already includes `"dataclass"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"dataclass"` explicitly.

## Default order

This order inherits [`class.order`](../reference/configuration.md#class-order).
Fields share the `attribute` position by default. To [give them their own position](../tutorial/built-in-groups.md#split-one-group)
only here, set `class.orders.dataclass.order = ["docstring", "field", "..."]`.

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | Required parameter | `price: int` |
| `field` | Optional parameter | `quantity: int = 1` |
| `field` | Field omitted from the constructor | `tags: list = field(init=False)` |
| `class-variable` | Shared value excluded from the constructor | `count: ClassVar[int] = 0` |
| `attribute` | Input passed to `__post_init__` | `token: InitVar[str]` |
| `attribute` | Marker for keyword-only fields | `_: KW_ONLY` |
| `name:__post_init__` | Initialization hook selected by name | `def __post_init__(self)` |

</div>

## Formatting example

The fields move above `total`. A call to `Order(20, 3)` still sets `price` to 20 and `quantity` to 3.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-dataclass/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="6 7"
    --8<-- "docs-dataclass/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-dataclass/change.diff"
    ```

Copy **Before** to `orders.py` and preview the change.

```sh { .copy }
ordnung format --diff orders.py
```

## Complete annotated example

Save this example as `orders.py`. The comments show the group selected for each declaration.

```python { .copy }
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

```sh { .copy }
ordnung groups orders.py
```

Look for `order dataclass` on the class line. The report lists declarations in source order.

## Limitations

[Declaration order](../advanced/safety.md#declaration-order) protects the constructor signature.
The outer annotation matters. `Annotated[ClassVar[int], "tag"]` is classified as a field.
With postponed annotations, quoting `"ClassVar[int]"` can also turn a shared variable into a field.

The annotated example defines its own `__init__` to show its position. A custom constructor
must call `__post_init__` itself if it needs the hook.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.dataclass`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
