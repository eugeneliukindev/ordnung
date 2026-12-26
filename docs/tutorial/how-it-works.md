# How it works

`ordnung groups` explains how the formatter reads your code. It lists members in
source order, so you can compare each line with the order you configured.

## Choose a scope

A module and its classes have independent orders. In the [tutorial](first-steps.md),
`module.order` determines where `Order` sits relative to imports and functions.
The order inside `Order` determines where `total` sits relative to its fields.

For a class, ordnung tries the first matching [explicit rule](../advanced/orders.md),
then the enabled [framework orders](../examples/index.md), then the general `class.order`.
A dataclass can use the general layout while retaining its field semantics.

## Assign a group

Imagine you want `__str__` next to `__repr__`. Both methods belong to `representation`,
which is a more specific kind of `dunder-method`. The closest listed group wins.

| Groups listed in the order | Selected group for `__str__` |
| --- | --- |
| `method` | `method` |
| `method`, `dunder-method` | `dunder-method` |
| `method`, `dunder-method`, `representation` | `representation` |

This explains why the same code can have different labels in two projects.
See [Member classification](order.md) for fields and private names, or [Built-in groups](built-in-groups.md) to change their positions.

## Order the members

Groups follow their positions in the configured array. Inside a group, members keep
their original order unless you choose [another sort mode](sorting.md).

A dependency can prevent a move. For example, `LIMIT = default_limit()` must stay
below the function it calls at import time. Check the [safety rules](../advanced/safety.md)
when a declaration stays in place.

## Inspect the result

Run `ordnung groups orders.py` to see which group each member matched.
[Read a report line by line](../reference/cli.md#read-the-groups-report) or
[preview the changes](../reference/cli.md#preview-changes).
