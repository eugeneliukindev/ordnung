# Named class orders

Use an order to describe **where members go** and a rule to describe **which classes use it**.
Several rules can share one order.

## Match a project convention

```toml
[tool.ordnung.class.orders.service]
order = ["docstring", "attribute", "name:__init__", "name:__call__", "operations", "..."]
groups.operations = { kind = ["method"], name = ["execute", "handle"] }

[[tool.ordnung.class.rules]]
match = { name = ["*Service", "*UseCase"] }
use = "service"

[[tool.ordnung.class.rules]]
match = { base = ["app.core.Operation"] }
use = "service"
```

Both `MailService` and `RegisterUseCase` use `service`. A class that inherits directly from
`app.core.Operation` uses the same order even with a different name.
A new custom order needs a rule. Editing a shipped order keeps its automatic match.

## Choose integrations

```toml
[tool.ordnung.class]
builtin = ["...", "sqlalchemy", "pytest"]

[tool.ordnung.class.orders.sqlalchemy]
order = ["docstring", "dunder-variable", "column", "relationship", "..."]

[[tool.ordnung.class.rules]]
match = { base = ["app.http.JsonRequest"] }
use = "pydantic"
```

1. The first matching entry in `class.rules` wins. `match = {}` matches every class.
2. Otherwise ordnung tries the enabled [built-in orders](../examples/index.md#built-in-class-orders) from left to right.
3. Otherwise it uses `class.order`.

`match` accepts `name`, `kind`, `base`, `metaclass` and `decorator`. Each takes a list.
All supplied filters must match. `kind` uses module groups such as `enum` or `dataclass`.

A repeated integration keeps its first position. Put `"pytest"` before `"..."` if it should win over unittest.

`builtin = []` disables automatic selection. An explicit rule can still select a shipped order.
A custom order inherits `class.order` at its definition.
Dataclasses and msgspec structs inherit `class.order` unless you configure their named
orders separately. Other shipped orders supply their own sequence and local groups.
`"..."` inserts the remaining inherited entries in either case.

## What recognition can see

The selected order controls placement. Model recognition still applies when automatic order
selection is disabled or another order wins. For example, `TestStatus(Enum)` preserves its
enumeration values even with `pytest` first in `builtin`.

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

List the selected group in the order to give it a separate position. The
[model example](migration.md#move-a-class-override) shows both settings together.
Annotations such as `count: int = 0` follow the [model rules](../tutorial/order.md#attributes-and-fields).

## Keep a class as written

```toml
[tool.ordnung.class.orders.original]
order = ["*"]

[[tool.ordnung.class.rules]]
match = { metaclass = ["app.registry.OrderedMeta"] }
use = "original"
```

This keeps the source sequence with the default `sort = "source"`.
Use [skip comments](safety.md) for a hard boundary even when sorting by name.
