# Nested orders

Use a nested [`order`](../reference/configuration.md#class-order) to keep properties together
and put private properties last within the block.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-nested/ordnung.toml"
```

Inside the block, `"*"` means the remaining properties. Here public properties come first.
The local `sort` applies within each subgroup. A custom group's own `sort` takes precedence.

For example, if the properties appear as `_cost`, `total`, `price`, the new order is
`price`, `total`, `_cost`. Public names sort alphabetically before the private subgroup.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="prices.py" }
    --8<-- "docs-nested/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="prices.py" hl_lines="2 3 4 10 11 12"
    --8<-- "docs-nested/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff prices.py"
    --8<-- "docs-nested/change.diff"
    ```

## What can go inside

- Descendants in the [module](../examples/module.md#module-groups) or
  [class](../examples/class.md#class-groups) tree.
- Custom groups with `kind` restricted to the parent or its descendants.
- A `name:` entry or another nested order.

Keep `private` and `mangled` at the top level. They span unrelated kinds.
List each entry only once across an order and its nested blocks.
