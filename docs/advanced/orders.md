# Named orders

[Added in 0.6](migration.md#move-a-class-override){ .availability }

Use [`class.orders`](../reference/configuration.md#named-orders) to describe **where members go**
and [`class.rules`](../reference/configuration.md#rules) to select **which classes use that order**.
Several rules can share one order.

## Match a project convention

The [tutorial](../tutorial/first-steps.md#set-a-convention-for-services) puts `submit`
first in service classes. Here we want a different order for repositories. Keep the
constructor first, then group reads above writes. Save this as `ordnung.toml` or append
it to the tutorial configuration.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-repository/ordnung.toml"
```

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="repositories.py" }
    --8<-- "docs-repository/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="repositories.py" hl_lines="5 6"
    --8<-- "docs-repository/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff repositories.py"
    --8<-- "docs-repository/change.diff"
    ```

`get` matches the `reads` group. `add` stays with ordinary methods. A method named
`get_or_create` would also match `get*`. Use an exact name if that operation counts as a write.

Save **Before** as `repositories.py` and run `ordnung groups repositories.py`.
Look for `order repository` on the class and `reads` next to `get`.

## Share an order across rules

Both rules above select `repository`. `OrderRepository` matches by name.
`Archive(Store)` can match by base class when `Store` is imported from `app.db`.
A new custom order needs a rule. Editing a built-in order keeps its existing match.

## Choose integrations

Use [`class.builtin`](../reference/configuration.md#builtin) to add SQLAlchemy and pytest. Apply the Pydantic
order to classes that inherit from `app.http.JsonRequest`.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    builtin = ["...", "sqlalchemy", "pytest"]

    [tool.ordnung.class.orders.sqlalchemy]
    order = ["docstring", "dunder-variable", "column", "relationship", "..."]

    [[tool.ordnung.class.rules]]
    match = { base = ["app.http.JsonRequest"] }
    use = "pydantic"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    builtin = ["...", "sqlalchemy", "pytest"]

    [class.orders.sqlalchemy]
    order = ["docstring", "dunder-variable", "column", "relationship", "..."]

    [[class.rules]]
    match = { base = ["app.http.JsonRequest"] }
    use = "pydantic"
    ```

1. The first matching entry in `class.rules` wins. `match = {}` matches every class.
2. Otherwise ordnung tries the enabled [built-in orders](../examples/index.md#built-in-class-orders) from left to right.
3. Otherwise it uses `class.order`.

See [class rule filters](../reference/filters.md#accepted-keys) for the keys accepted by `match`.

A repeated integration keeps its first position. Put `"pytest"` before `"..."` if it should win over unittest.

`builtin = []` disables automatic selection. An explicit rule can still select a shipped order.
A custom order inherits `class.order` at its definition.
Dataclasses and msgspec structs inherit `class.order` unless you configure their named
orders separately. Other shipped orders supply their own sequence and can define
[local groups](../reference/framework-groups.md).
`"..."` inserts the remaining inherited entries in either case.

## When two orders match

Suppose a class name starts with `Test` and the class also inherits from `Enum`.
Which rule wins? Try this in an empty directory.

Save as `ordnung.toml`. This puts pytest first and asks for `CLOSED` at the top.

```toml { .copy }
class.builtin = ["pytest", "..."]
class.orders.pytest.order = ["name:CLOSED", "..."]
```

Save as `states.py` and run `ordnung groups states.py`.

```python { .copy }
from enum import Enum


class TestStatus(Enum):
    OPEN = 1
    CLOSED = 2
```

```text
states.py
  module
     1  import       enum
     4  enum         TestStatus
  class TestStatus (order pytest)
     5  attribute    OPEN
     6  name:CLOSED  CLOSED      kept after attribute `OPEN` at line 5: enum members keep their declaration order
```

- **Order.** The header shows `pytest` because `TestStatus` matches `Test*` first.
- **Group.** The pytest order groups `OPEN` under `attribute`. The explicit name selects `CLOSED`.
- **Constraint.** Python iterates over enum members in declaration order. Moving `CLOSED` ahead of
  `OPEN` would change that sequence, so `ordnung check --diff states.py` produces no patch.

## What recognition can see

Ordnung recognizes enum members and model fields even with `builtin = []`. The chosen order
determines which groups appear in the report. For example, a dataclass field appears as
`attribute` until you [give fields their own position](../tutorial/built-in-groups.md#split-one-group).

SQLAlchemy is an exception. Many unrelated classes inherit from a class called `Base`.
Select the [SQLAlchemy order](../examples/sqlalchemy.md) to enable its column detection.

Automatic integrations follow direct imports and known local base classes in the same file.
For example, `class User(Record)` can inherit recognition from `class Record(BaseModel)`.
Explicit `base` filters still check the bases written on the class.
For a project base imported from another module, use a rule with its full name.

Ordnung resolves import aliases and simple module-level aliases with a single binding.
A repeated assignment or a dynamic base can prevent recognition. The engine never imports
the model or evaluates annotations. Use `ordnung groups FILE` to check the selected group.

## Ordinary assignments

Use `plain-assignments` in a named order to classify assignments such as `count = 0`.

| Setting | Group for `count = 0` |
| --- | --- |
| Omitted | `attribute` in an ordinary class, `class-variable` in a dataclass |
| `"class-variable"` | `class-variable` |
| `"field"` | `field` |

This setting applies to assignments the model leaves undecided. An enum value remains
an enum member, and an explicit `attrs.field()` remains a field. Uppercase names can
still match `constant` when classified as class variables.

List the selected group in the order to give it a separate position. The
[model example](migration.md#move-a-class-override) shows both settings together.
Annotations such as `count: int = 0` follow the [model rules](../tutorial/order.md#attributes-and-fields).

## Keep a class as written

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.original]
    order = ["*"]

    [[tool.ordnung.class.rules]]
    match = { metaclass = ["app.registry.OrderedMeta"] }
    use = "original"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.original]
    order = ["*"]

    [[class.rules]]
    match = { metaclass = ["app.registry.OrderedMeta"] }
    use = "original"
    ```

This keeps the source sequence with the default `sort = "source"`.
Use [skip comments](safety.md) for a hard boundary even when sorting by name.
