# Enum

Keep enum values together while preserving the order in which Python creates them.

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability } **Enabled by default**

## Detection

The module kind `enum` selects this order. It covers bases matching `enum.*Enum` or
`enum.*Flag`, including `Enum`, `IntEnum`, `StrEnum`, `Flag` and `IntFlag`.

## Configuration

The `ordnung` preset already includes `"enum"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"enum"` explicitly.

## Default order

Use `class.orders.enum.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "name:_ignore_", "name:_generate_next_value_", "enum-member", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `name:_ignore_` | Names excluded from membership | `_ignore_ = ["temporary"]` |
| `name:_generate_next_value_` | Hook that computes automatic values | `def _generate_next_value_(...)` |
| `enum-member` | Values, aliases and declarations marked with `@enum.member` | `PENDING = OPEN` |
| `*` | Remaining declarations, including helpers | `def label(self)` |

</div>

## Formatting example

`CLOSED` moves up next to `OPEN`. Their relative order matters when you iterate over `Status`.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="states.py" }
    --8<-- "docs-enum/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="states.py" hl_lines="5 6"
    --8<-- "docs-enum/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff states.py"
    --8<-- "docs-enum/change.diff"
    ```

Copy **Before** to `states.py` and preview the change.

```sh { .copy }
ordnung format --diff states.py
```

## Complete annotated example

Save this example as `states.py`. The comments show the group selected for each declaration.

```python { .copy }
from enum import Enum, member


class Status(Enum):  # enum - selects the enum order
    """Order states."""  # docstring - describes the enumeration

    _ignore_ = ["temporary"]  # name:_ignore_ - names excluded from the enumeration

    @staticmethod
    def _generate_next_value_(name, start, count, last_values):  # name:_generate_next_value_ - sets auto values
        return count

    OPEN = "open"  # enum-member - an enum member, even though its name is uppercase

    @member
    def callback(): ...  # enum-member - the decorator turns a function into a value

    CLOSED = "closed"  # enum-member - members keep their source order

    temporary = 0  # * - excluded by _ignore_

    def label(self): ...  # * - the enum order puts other methods after the members
```

```sh { .copy }
ordnung groups states.py
```

Look for `order enum` on the class line. The report lists declarations in source order.

## Limitations

A value wrapped in `enum.nonmember()` falls through to `*`. An uppercase value can
still be a member, even with a `ClassVar` annotation. The [enum constraints](../advanced/safety.md#declaration-order)
preserve member order even when a name selector would move a member ahead of another.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.enum`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
