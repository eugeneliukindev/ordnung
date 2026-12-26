# Nested orders

Keep properties together and put private properties last within the block.

```toml
[tool.ordnung.class]
order = [
    "docstring",
    "attribute",
    { group = "property", order = ["*", "private-property", "mangled-property"], sort = "name" },
    "...",
]
```

Inside the block, `"*"` means the remaining properties. Here public properties come first.
The local `sort` applies within each subgroup. A custom group's own `sort` takes precedence.

## What can go inside

- Descendants in the [module](../examples/module.md#module-groups) or
  [class](../examples/class.md#class-groups) tree.
- Custom groups with `kind` restricted to the parent or its descendants.
- A `name:` entry or another nested order.

Keep `private` and `mangled` at the top level. They span unrelated kinds.
List each entry only once across an order and its nested blocks.
