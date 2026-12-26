# File overrides

Use `[[tool.ordnung.overrides]]` for exceptions within one project.

```toml
[tool.ordnung]
extend-exclude = ["generated/**"]

[[tool.ordnung.overrides]]
files = ["tests/**"]
module.order = ["...", "fixture", "test"]
class.builtin = ["...", "pytest"]

[[tool.ordnung.overrides]]
files = ["tests/legacy/**"]
class.builtin = []
class.rules = []
class.order = ["*"]
```

Patterns follow `.gitignore` syntax relative to the configuration directory.
A file in `tests/legacy` matches both entries. Its module keeps the test order from the first.
The second clears both automatic and explicit class selection.

- Later matches replace `sort`, `extend-safe-decorators`, `extend-registering-bases` and `class.rules` when supplied.
- Groups and named orders merge by name. A new group definition replaces the earlier definition.
- A later order can reuse an earlier local group, even after an intermediate order omitted it.
  The exported settings include only groups that the final orders use.
- `order` and `builtin` replace the preceding list unless you include `"..."` to extend it.

A rule may select a named order declared by an earlier override. The file must match both
patterns for that declaration to be available. If it only matches the rule, ordnung reports
the missing order and the affected path. Put shared definitions in `[tool.ordnung.class.orders]`
when several unrelated patterns need them.

Verify one file with `ordnung check --show-settings tests/legacy/test_orders.py`.
Use [project exclusions](../tutorial/configuration.md) to skip files entirely.
