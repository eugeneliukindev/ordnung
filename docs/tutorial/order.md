# Member classification

A declaration can have a specific kind such as `field` and appear as `attribute`
in `ordnung groups`. The kind comes from the source and class context.
The displayed group comes from the active order.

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

See [Built-in groups](built-in-groups.md#split-one-group) to give fields and shared state
different positions in the same class.

## Name variants

A private variant accepts `_x` and `__x`. Classes also have mangled variants for `__x` only.
When both variants are listed, `__x` belongs to the mangled group. A blank cell in the
reference table means there is no separate variant for this kind. Integration-specific
groups like `validator` belong to the [named order](../advanced/orders.md) that defines them.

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
