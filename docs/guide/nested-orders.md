# Nested orders

A nested order orders the groups below one [built-in group](../reference/groups.md), in its place.

## Config

```toml
[tool.ordnung.class]
group-order = ["field", { group = "method", group-order = ["property", "dunder-method", "*"], sort = "name" }]
```

## Keys

| Key | Required | Value |
| --- | --- | --- |
| `group` | yes | a built-in group of the scope; inside another nested order, a group below its `group` |
| `group-order` | yes | groups below `group`, groups of your own whose `kind` is `group` or below it, `name:<name>`, `*`, nested orders |
| `sort` | no | `"source"` or `"name"` for the groups inside; that of the order around it when left out |

`*` inside stands for the members of `group` itself. The one above is the same as
`["field", "property", "dunder-method", "method"]`, each sorted by name.

## Examples

??? example "A module: the classes together, enums first"

    ```toml
    [tool.ordnung.module]
    group-order = ["import", { group = "class", group-order = ["enum", "exception", "*"] }, "function", "*"]
    ```

    ```python
    import enum


    class Status(enum.Enum):
        NEW = "new"
        PAID = "paid"


    class OutOfStock(Exception):
        pass


    class Store:
        pass


    def load():
        return Store()
    ```

The groups and their subgroups are in [the trees of the built-in groups](../reference/groups.md). A group with none, such
as `field`, can still be nested: `{ group = "field", group-order = ["name:id", "*"] }`.

## Rules

!!! warning

    These are mistakes of the config:

    | Written | The error |
    | --- | --- |
    | `{ group = "methods", ... }` | no built-in group `methods` of a class to nest |
    | `{ group = "method", group-order = ["field"] }` | `field` is not below `method` |
    | `"method"` beside `{ group = "method", group-order = ["*"] }` | `method` is listed twice |

## See also

- [The order of groups](group-order.md): the entries a nested order stands among.
- [The built-in groups](../reference/groups.md): which groups have subgroups to order.
- [Private members](private.md): the private members at the end of their group.
