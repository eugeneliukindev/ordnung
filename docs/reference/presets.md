# Presets

A preset supplies module and class orders. You can [change selected entries](../tutorial/order.md)
with `"..."`. Use `ordnung check --show-settings FILE` for the complete arrays.

## `ordnung`

```toml
[tool.ordnung]
preset = "ordnung"
```

The [default order](configuration.md#the-default-config) places imports, loggers, types and data
above classes and functions.
A regular class starts with its docstring, special variables, constants, shared variables,
attributes and nested classes. Model fields share the `attribute` position unless the order
lists `field` separately. Construction follows in the order `__new__`, `__init__`,
`__post_init__`. Ordinary private methods follow public methods.
`__call__` and `__await__` belong with special methods.

The [automatic class orders](../examples/index.md#built-in-class-orders) can replace this sequence.
Dataclasses and msgspec structs inherit it unless you customize their named orders.

## `minimal`

```toml
[tool.ordnung]
preset = "minimal"
```

Keeps the module header first. A class starts with its docstring, attributes and
`initialization` methods (`__new__`, `__init__` and `__post_init__`).
Within `initialization` the three methods retain source order by default.
The remaining members keep their relative order too.
Existing configurations may still select `preset = "pep8"`. Exported settings use `minimal`.

## `cce`

```toml
[tool.ordnung]
preset = "cce"
```

Follows the conventions of `flake8-class-attributes-order`. It puts a nested `Meta` first
after the docstring and separates relation fields, properties, static methods, class methods
and ordinary methods. See the [preset-specific groups](../examples/class.md#preset-groups).

Both `minimal` and `cce` start with no automatic class matches. Enable any of the
[built-in orders](../advanced/orders.md) explicitly.
