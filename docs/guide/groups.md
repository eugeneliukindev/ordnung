# Groups of your own

A group of your own is a filter of members, named in the table of its scope, and listed in its `group-order`.

## Config

```toml
[tool.ordnung.module.groups]
handlers = { kind = ["function"], name = ["on_*"] }

[tool.ordnung.class.groups]
changes = { kind = ["method"], name = ["add", "remove"] }

[tool.ordnung.module]
group-order = ["handlers", "..."]

[tool.ordnung.class]
group-order = ["field", "changes", "property", "method"]
```

## Where they live

| Table | Its groups stand in |
| --- | --- |
| `[tool.ordnung.module.groups]` | `module.group-order` |
| `[tool.ordnung.class.groups]` | `class.group-order`, `class.builtin`, `class.overrides` |

??? example "The class above, with `changes`"

    ```python
    class Order:
        items: list[int]

        def add(self, item):
            self.items.append(item)

        def remove(self, item):
            self.items.remove(item)

        @property
        def total(self):
            return sum(self.items)

        def __repr__(self):
            return f"Order({self.total})"
    ```

## Fields

The values of a field mean "or", the fields together "and":

| Field | Value |
| --- | --- |
| `kind` | built-in groups, with every group below them in the tree |
| `name` | globs of the name |
| `visibility` | `public`, `private`, `mangled`, `dunder`, `sunder` |
| `decorator` | globs of the full name of a decorator |
| `base` | globs of the full name of a direct base class; classes only |
| `metaclass` | globs of the full name of the metaclass written on a class, `class A(metaclass=M)`; classes only |
| `annotation` | globs of the full name of the annotation, such as `typing.ClassVar` or `sqlalchemy.orm.Mapped` |
| `value` | globs of the full name of what is called, subscripted or named on the right of an assignment, such as `sqlalchemy.orm.relationship` |
| `async` | `true` or `false` |
| `sort` | `"source"` or `"name"`, in place of the `sort` of the config |

## Rules

!!! warning

    These are mistakes of the config:

    - a group with no field but `sort`;
    - a `kind` of the other scope, such as `function` in `class.groups`;
    - a group in no order of its scope: a name mistyped, or forgotten;
    - `sort = "name"` on fields: fields keep their order.

Your groups add to those of the [preset](../presets.md) and of [`builtin`](some-classes.md#built-in-orders); one of the
same name, such as `meta` of the preset `cce`, replaces it.

## See also

- [The order of groups](group-order.md): where a group is listed.
- [The built-in groups](../reference/groups.md): the names `kind` takes.
- [Nested orders](nested-orders.md): a group of your own inside the entry of a built-in one.
