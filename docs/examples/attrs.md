# attrs

Group fields, initialization hooks and validators in attrs classes.

[Added in 0.6](../help/changelog.md#06){ .availability } **Enabled by default**

## Detection

The `attrs` and `attr` decorators `define`, `frozen` and `mutable` select this order.
Ordnung also recognizes `@attr.s` and `@attr.attrs`.

## Configuration

The `ordnung` preset already includes `"attrs"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"attrs"` explicitly.

## Default order

Use `class.orders.attrs.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "dunder-variable", "constant", "class-variable", "attribute",
    "field", "nested-class", "name:__attrs_pre_init__", "name:__attrs_post_init__",
    "validator", "default", "classmethod", "staticmethod", "abstract-method",
    "property", "method", "dunder-method", "private-method", "mangled-method", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | `attrs.field`, `attr.field`, `attr.ib`, `attr.attrib` or an eligible annotation | `price: int` |
| `class-variable` | Shared setting, including `ClassVar` | `count: ClassVar[int] = 0` |
| `name:__attrs_pre_init__` | Hook before initialization | `def __attrs_pre_init__(self)` |
| `name:__attrs_post_init__` | Hook after initialization | `def __attrs_post_init__(self)` |
| `validator` | Decorator ending in `.validator` | `@price.validator` |
| `default` | Decorator ending in `.default` | `@price.default` |

</div>

## Formatting example

The annotation and `field(default=1)` stay together, in constructor order. The method moves below them.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-attrs/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="6 7"
    --8<-- "docs-attrs/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-attrs/change.diff"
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

```sh { .copy }
ordnung groups orders.py
```

Look for `order attrs` on the class line. The report lists declarations in source order.

## Limitations

With `@attrs.define`, `size: int = 0` counts as a field. With `@attr.s` or `@attr.attrs`,
the same declaration is a class variable unless you set `auto_attribs=True`.
An explicit `auto_attribs=False` limits field detection to factories.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.attrs`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
