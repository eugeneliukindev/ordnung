# Enum

The `ordnung` preset recognizes `Status` by its `Enum` base. The `_ignore_` setting comes
before the members. Uppercase names such as `OPEN` use `enum-member` here.
Aliases such as `PENDING = OPEN` also belong to `enum-member`. A value wrapped in `enum.nonmember()`
falls through to `*` in this order. Members keep their declaration order.

Save the Python example as `states.py`. Run `ordnung groups states.py` and look for
`class Status (order enum)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
