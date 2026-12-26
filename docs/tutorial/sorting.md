# Sorting

Use [`sort`](../reference/configuration.md#sort) with its default `"source"` to keep the original order inside each group.
Use `"name"` for an alphabetical list or `"calls"` to put callers above helpers.

## Compare the three modes

Save this configuration as `ordnung.toml`. In `report.py`, only `report` calls
another function in the group, `render`. The **After** tab shows the result for `calls`.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-sorting/ordnung.toml"
```

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="report.py" }
    --8<-- "docs-sorting/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="report.py" hl_lines="1 2"
    --8<-- "docs-sorting/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff report.py"
    --8<-- "docs-sorting/change.diff"
    ```

| Mode | Result |
| --- | --- |
| `source` | `render`, `report`, `archive` |
| `name` | `archive`, `render`, `report` |
| `calls` | `report`, `render`, `archive` |

References through `self`, `cls` and the class name count too. Passing a helper as a callback
can affect the order even when the caller never invokes it directly.

## Sort one group differently

Keep `calls` for ordinary functions and list HTTP handlers alphabetically.
Each group sorts independently. A caller in one group cannot pull a helper
out of another group.

```toml { .copy title="ordnung.toml" }
sort = "calls"

[module]
groups.handlers = { decorator = ["litestar.get"], sort = "name" }
order = ["...", "handlers"]
```

Dependencies and [field order](../advanced/safety.md) take priority.
A custom group with `kind = ["field"]` only accepts `sort = "source"`.
To sort only one built-in group, use a [nested order](../advanced/nested-orders.md).
