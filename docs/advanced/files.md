# File overrides

Use [`overrides`](../reference/configuration.md#overrides) to opt in only where a naming convention is reliable.
A class named `Base` could mean a database model in one package and a plain Python class elsewhere.

```text
ordnung.toml
shop/
    db/records.py
    services.py
tests/
    test_orders.py
generated/
```

## Keep the exceptions local

```toml { .copy title="ordnung.toml" }
extend-exclude = ["generated/**"]

[[overrides]]
files = ["shop/db/**"]
class.builtin = ["...", "sqlalchemy"]

[[overrides]]
files = ["tests/**"]
class.builtin = ["...", "pytest"]
```

| File | Expected effect |
| --- | --- |
| `shop/db/records.py` | [Mapped columns above other attributes](../examples/sqlalchemy.md) |
| `shop/services.py` | Regular class order |
| `tests/test_orders.py` | [Setup before tests](../examples/pytest.md) |
| `generated/client.py` | Excluded from directory scans |

## Roll out directory by directory

```sh { .copy }
ordnung check --show-files
ordnung check --show-settings shop/db/records.py
ordnung format --diff shop/db
```

Review that change before including the service and test directories. An explicit file
path bypasses exclusions unless `--force-exclude` is set. Use that flag in hooks
that pass a list of changed files.

## When two patterns match

Append this to the same `ordnung.toml` to preserve the member sequence of legacy
test classes while still arranging module-level fixtures and tests.

```toml { .copy }
[[overrides]]
files = ["tests/legacy/**"]
module.order = ["...", "fixture", "test"]
class.builtin = []
class.rules = []
class.order = ["*"]
```

A legacy file matches `tests/**` first. The later override clears automatic and explicit
class selection and groups all class members together. With the default `sort = "source"`,
those members stay in place.

## Merge rules

Patterns follow `.gitignore` syntax relative to the configuration directory.

- Later matches replace `sort`, `extend-safe-decorators`, `extend-registering-bases` and [`class.rules`](../reference/configuration.md#rules) when supplied.
- Groups and named orders merge by name. A new group definition replaces the earlier definition.
- A later order can reuse an earlier local group, even after an intermediate order omitted it.
  The exported settings include only groups that the final orders use.
- `order` and `builtin` replace the preceding list unless you include `"..."` to extend it.

A rule may select a named order declared by an earlier override. The file must match both
patterns for that declaration to be available. If it only matches the rule, ordnung reports
the missing order and the affected path. Put shared definitions in `[tool.ordnung.class.orders]`
when several unrelated patterns need them.

Verify one file with `ordnung check --show-settings tests/legacy/test_orders.py`.
Use [project exclusions](../reference/configuration.md#exclude) to skip files entirely.
