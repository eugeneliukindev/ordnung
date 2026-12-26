# msgspec

Keep struct fields in declaration order and place the post-init hook before other methods.

[Added in 0.6](../help/changelog.md#06){ .availability } **Enabled by default**

## Detection

A base of `msgspec.Struct` or `msgspec.structs.Struct` selects the `msgspec` order.

## Configuration

The `ordnung` preset already includes `"msgspec"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"msgspec"` explicitly.

## Default order

This order inherits [`class.order`](../reference/configuration.md#class-order).
Fields share the `attribute` position by default. To [give them their own position](../tutorial/built-in-groups.md#split-one-group)
only here, set `class.orders.msgspec.order = ["docstring", "field", "..."]`.

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | Annotated struct member | `quantity: int = 1` |
| `class-variable` | Plain assignment or explicit `ClassVar` | `currency = "USD"` |
| `name:__post_init__` | Hook selected by name | `def __post_init__(self)` |

</div>

## Formatting example

`price` and `quantity` come first. The post-init hook runs when the struct is created, so the layout places it before `total`.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-msgspec/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="5 6 8"
    --8<-- "docs-msgspec/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-msgspec/change.diff"
    ```

Copy **Before** to `orders.py` and preview the change.

```sh { .copy }
ordnung format --diff orders.py
```

## Complete annotated example

Save this example as `orders.py`. The comments show the group selected for each declaration.

```python { .copy }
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

```sh { .copy }
ordnung groups orders.py
```

Look for `order msgspec` on the class line. The report lists declarations in source order.

## Limitations

A default value alone does not declare a struct field. Add an annotation to make
`quantity` a field. Even a custom order preserves the relative order of annotated members.
Use `__post_init__` for checks after construction.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.msgspec`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
