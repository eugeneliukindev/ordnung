# Choose an order

Use `module.order` for top-level definitions and `class.order` for members of an ordinary class.
Each array reads from top to bottom.

```toml
[tool.ordnung.module]
order = ["docstring", "import", "constant", "...", "name:main", "main-block"]

[tool.ordnung.class]
order = ["docstring", "attribute", "name:__init__", "property", "method", "*"]
```

## Extend or replace

- `"..."` inserts inherited entries here. Entries you listed yourself keep their new positions.
- `"*"` groups members that have no listed match. If omitted, these members go last.
- `"name:main"` selects a name. Patterns such as `"name:create_*"` work too.

The module keeps the preset's remaining groups. The class uses a complete replacement.
A [named order](../advanced/orders.md) can take precedence over `class.order`.

## Attributes and fields

Use `attribute` to keep declarations together. Add `field` when you want a separate
position for model fields, or `class-variable` for shared state.

In an ordinary class, `age: int = 18` and `count = 0` both bind a name on the class.
The annotation alone says little about how instances use it. A dataclass gives the
annotation a specific role. Its generated constructor accepts `age` and skips `count`.

| Declaration | Ordinary class | `@dataclass` |
| --- | --- | --- |
| `name: str` | `attribute` | `field` |
| `age: int = 18` | `attribute` | `field` |
| `count = 0` | `attribute` | `class-variable` |
| `count: ClassVar[int] = 0` | `class-variable` | `class-variable` |
| `LIMIT: int = 10` | `constant` | `field` |
| `LIMIT: ClassVar[int] = 10` | `constant` | `constant` |

The table shows the most specific kind of each declaration. `ordnung groups` reports
the position selected by your configuration. The default class order puts fields in
`attribute`. Compare these two orders.

=== "Keep declarations together"

    ```toml
    [tool.ordnung.class]
    order = ["docstring", "attribute", "method", "*"]
    ```

    Even a dataclass field appears as `attribute` because that is its closest listed parent.

=== "Separate shared state and fields"

    ```toml
    [tool.ordnung.class]
    order = ["docstring", "constant", "class-variable", "field", "attribute", "method", "*"]
    ```

    Each listed subgroup gets its own position. Other declarations still use `attribute`.

[Declaration order](../advanced/safety.md#declaration-order) can take precedence over either layout.
See [how to read the output](../reference/cli.md#read-the-groups-report) for a worked example.

## Private names

This ordinary class shows the default `ordnung` preset. Attributes stay together.
Private class methods and properties still belong to their specific groups.

```python
class Order:
    number: int  # attribute
    _items: list[int]  # attribute
    __note: str  # attribute

    @classmethod
    def _restore(cls): ...  # classmethod

    @property
    def _total(self): ...  # property

    def submit(self): ...  # method

    def __len__(self): ...  # dunder-method

    def _check(self): ...  # private-method
    def __clear(self): ...  # mangled-method
```

A listed `private-method` takes `_check`. A listed `mangled-method` takes `__clear`.
A special name such as `__len__` has its own group.

### Optional fallbacks

Use `"private"` to collect remaining private names across kinds, including `_x_` and `__x`.
Add `"mangled"` for a separate `__x` group. Explicit private variants take priority.
Neither fallback is in the default preset.

See the [complete module](../examples/module.md) and [class](../examples/class.md) group trees.
To identify project-specific members, [define a group](custom-groups.md).
