# Sort within groups

Start with `sort = "source"` to keep the original order inside each group.
Use `"name"` for an alphabetical list or `"calls"` to put callers above helpers.

```toml
[tool.ordnung]
sort = "calls"

[tool.ordnung.module]
groups.handlers = { decorator = ["litestar.get"], sort = "name" }
order = ["...", "handlers"]
```

The handlers sort by name. Other groups follow the call graph.
For example, `report()` appears before `render()` when both belong to the same group
and `report()` calls `render()`. A separate `private-function` group keeps private helpers
in their own section.

Method calls through `self`, `cls` and the class name count too.
Dependencies and [field order](../advanced/safety.md) take priority.
A custom group with `kind = ["field"]` only accepts `sort = "source"`.

To sort one built-in group independently, [nest an order](../advanced/nested-orders.md).
