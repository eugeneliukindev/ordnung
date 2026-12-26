# Group filters

A custom group selects declarations inside a module or class.
A class rule selects the order for an entire class.
Both require **all** specified conditions to match. Within one list **any** entry can match.

## Accepted keys

All keys below work in [module groups](configuration.md#groups) and [class groups](configuration.md#class-groups).
The second column marks
the subset you can also use in [`class.rules`](configuration.md#rules).

<div class="reference-lookup" data-filter="Filter by key or example" markdown>

| Key | Also in `class.rules.match` | Matches |
| --- | --- | --- |
| `kind` | Yes | Built-in group names and their descendants, e.g. `["method"]`. Class rules use module kinds such as `["enum"]`. |
| `name` | Yes | Declared name, e.g. `["from_*", "parse_*"]` |
| `base` | Yes | Direct base of a class, e.g. `["app.Model"]` |
| `metaclass` | Yes | Explicit metaclass, e.g. `["app.RegistryMeta"]` |
| `decorator` | Yes | Decorator name, e.g. `["functools.cached_property"]` |
| `visibility` | No | Name categories from `public`, `private`, `mangled`, `dunder` and `sunder`, e.g. `["private", "mangled"]` |
| `annotation` | No | Annotation name, e.g. `["typing.ClassVar", "sqlalchemy.orm.Mapped"]` |
| `value` | No | Name referenced, called or subscripted on the right of an assignment, e.g. `["sqlalchemy.orm.relationship"]` |
| `async` | No | `true` requires an async declaration. `false` excludes async declarations. Combine with `kind` to target only functions or methods. |

</div>

Use arrays of strings for all keys except `async`. The name, base, metaclass, decorator,
annotation and value filters accept glob patterns. Use the full imported name for library
objects, even when the code uses an alias. For `kind`, choose a group from the
[module](../examples/module.md#module-groups) or [class](../examples/class.md#class-groups) tree.

## Custom group

Define at least one filter. Put the group in an order in the same scope.
A group can also set [`sort`](configuration.md#sort) for its members. Sorting does
not affect which declarations match.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    order = ["docstring", "loaders", "..."]
    groups.loaders = { kind = ["classmethod"], name = ["load_*", "from_*"], sort = "name" }
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    order = ["docstring", "loaders", "..."]
    groups.loaders = { kind = ["classmethod"], name = ["load_*", "from_*"], sort = "name" }
    ```

`loaders` accepts class methods with either prefix. The first matching custom group or
`name:` entry wins. A group in `class.orders.<name>.groups` takes priority over a shared
`class.groups` definition of the same name. Built-in group names are reserved. Check [Framework groups](framework-groups.md) for
filters supplied by an individual order.

## Class rule

`match` examines the class declaration. An empty `match = {}` selects every class.
`use` names the order for its body.
The first matching rule wins, ahead of automatic framework detection.

=== "pyproject.toml"

    ```toml { .copy }
    [[tool.ordnung.class.rules]]
    match = { name = ["*Request"], base = ["app.JsonBody"] }
    use = "pydantic"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [[class.rules]]
    match = { name = ["*Request"], base = ["app.JsonBody"] }
    use = "pydantic"
    ```

This rule selects the Pydantic order for `CreateRequest(app.JsonBody)`.
A class named `CreateRequest` with a different direct base fails the second condition.
Run `ordnung groups FILE` to inspect the selected order.
