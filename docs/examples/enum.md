# Enum

The `ordnung` preset recognizes `Status` by its `Enum` base. The `_ignore_` setting comes
before the members. Uppercase names such as `OPEN` use `enum-member` here.
Aliases such as `PENDING = OPEN` also belong to `enum-member`. A value wrapped in `enum.nonmember()`
falls through to `*` in this order. Members keep their declaration order.

Save the Python example as `states.py`. Run `ordnung groups states.py` and look for
`class Status (order enum)`.

```python
from enum import Enum


class Status(Enum):  # enum - selects the enum order
    """Order states."""  # docstring - describes the enumeration

    _ignore_ = ["temporary"]  # sunder-variable - names excluded from the enumeration

    OPEN = "open"  # enum-member - an enum member, even though its name is uppercase
    CLOSED = "closed"  # enum-member - members keep their source order

    def label(self): ...  # * - the enum order puts other methods after the members
```

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
