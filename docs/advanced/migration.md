# Upgrade from 0.5 to 0.6

Start with `ordnung version`. Version 0.6 changes both the configuration keys and the default
order. Even a project without a configuration file can get a different diff.

## Rename configuration keys

| In 0.5 | In 0.6 |
| --- | --- |
| `module.group-order` and `class.group-order` | `module.order` and `class.order` |
| `group-order` inside a nested block or file override | `order` in the same position |
| `[[tool.ordnung.class.overrides]]` | `[tool.ordnung.class.orders.NAME]` and `[[tool.ordnung.class.rules]]` |
| `[[tool.ordnung.overrides]]` for files | Keep this key |
| `preset = "pep8"` | `preset = "minimal"`. The old name remains an alias |

In [`ordnung.toml` and `.ordnung.toml`](../tutorial/configuration.md), omit the `tool.ordnung` prefix.

## Move a class override

Suppose a 0.5 override named `model` matched `app.db.Model`. Move `order`, `groups` and
`plain-assignments` under the order name. Keep `match` in the rule and set `use` to that name.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.model]
    plain-assignments = "field"
    order = ["docstring", "field", "attribute", "method", "*"]

    [[tool.ordnung.class.rules]]
    match = { base = ["app.db.Model"] }
    use = "model"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.model]
    plain-assignments = "field"
    order = ["docstring", "field", "attribute", "method", "*"]

    [[class.rules]]
    match = { base = ["app.db.Model"] }
    use = "model"
    ```

Preserve rule order. The first matching rule wins. Multiple rules can now
[use the same order](orders.md#match-a-project-convention).

## Review automatic matches

In 0.5 the default list was empty. The 0.6 `ordnung` preset enables
[nine integrations](../examples/index.md#built-in-class-orders). An explicit `builtin` list
still replaces the defaults. To keep automatic selection off, use the following setting.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    builtin = []
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    builtin = []
    ```

To keep the defaults and add SQLAlchemy and pytest, use `builtin = ["...", "sqlalchemy", "pytest"]`.
Disabling automatic selection leaves model recognition and [safety constraints](safety.md) in effect.

## Update group names

Review `order`, nested blocks and `kind` filters. For ordinary classes, `attribute` now
covers both `age: int = 18` and `count = 0`. Use `class-variable` for explicit `ClassVar`
and `field` to give model fields their own position. The default order groups them under `attribute`.
[Compare the same declarations](../tutorial/order.md#attributes-and-fields) in a regular class and a dataclass.

| In 0.5 | In 0.6 |
| --- | --- |
| `type-var`, `private-type-var` | `type-parameter`, `private-type-parameter` |
| `lifecycle` or the `pep8` group `init` | `initialization` covers `__new__`, `__init__` and `__post_init__` |
| `field` for enum values | `enum-member` |
| `outer-fields` in `cce` | `relation-field` |
| pytest `setup` and unittest `setup`, `class-setup` | Separate `setup`, `teardown`, `class-setup` and `class-teardown` |
| Django `managers` | `manager` |
| Pydantic `validators` | `validator` and `serializer` |
| SQLAlchemy `field` and `hybrids` | `column`, `relationship` and `hybrid` |

Integration groups now belong to their named order. For example, put `column` in
`class.orders.sqlalchemy.order`. The [SQLAlchemy example](../examples/sqlalchemy.md#groups)
shows which assignments match. User-defined names can stay unless they conflict with a built-in group.

## Check the changes

```sh { .copy }
ordnung check --show-settings src/models.py
ordnung groups src/models.py
ordnung check --diff
```

Review the [default orders](../reference/presets.md#ordnung). Private methods have
their own positions. To put `__init_subclass__`, `__call__` or `__await__` next to the constructors,
list them explicitly with `name:`. Apply the reviewed changes with `ordnung format` and run your tests.
