# The order of groups

`module.group-order` orders a module, `class.group-order` orders every class: a list of entries, top down.

## Config

```toml
[tool.ordnung.module]
group-order = ["docstring", "import", "constant", "class", "function", "*", "main-block"]

[tool.ordnung.class]
group-order = ["field", "name:__init__", "property", "method", "*"]
```

| Key | Default | Also in |
| --- | --- | --- |
| `module.group-order` | that of the [preset](../presets.md) | [overrides](some-files.md) |
| `class.group-order` | that of the [preset](../presets.md) | [overrides](some-files.md); an [order of some classes](some-classes.md) has its own |

## Entries

Both take the same entries:

| Entry | What goes there | Example |
| --- | --- | --- |
| a [built-in group](../reference/groups.md) | its members, and those of its subgroups not listed | `"constant"` |
| a [group of your own](groups.md) | the members its filter matches | `"handlers"` |
| `"name:<name>"` | one member by its name | `"name:main"` |
| `"*"` | the members of no group listed; without `*` they go last | `"*"` |
| `"..."` | the groups of the [preset](../presets.md) the list does not name, in the order of the preset | `["handlers", "..."]` |
| a nested order | the groups below one group, in its place | [Nested orders](../guide/nested-orders.md) |

## Change the order of the preset

`"..."` keeps the order of the [preset](../presets.md) and lets you change it: what you list stands where you list
it, and `"..."` brings the rest of the preset, in its order.

!!! warning "`*` and `\"...\"` are not the same"

    | | Stands for |
    | --- | --- |
    | `"*"` | the members of a class or a module that match no group listed |
    | `"..."` | the groups of the preset that you do not list yourself |

With the class order of [`ordnung`](../presets.md#ordnung), which starts `docstring`, `dunder-variable`, `constant`:

| `class.group-order` | The order |
| --- | --- |
| `["handlers", "..."]` | `handlers`, then all of the preset |
| `["...", "legacy"]` | all of the preset, then `legacy` |
| `["property", "..."]` | `property`, `docstring`, `dunder-variable`, ...: `property` moved up, out of its place |
| `["docstring", "property", "..."]` | `docstring`, `property`, `dunder-variable`, ... |
| `["...", "dunder-method"]` | the preset without `dunder-method`, then `dunder-method` |

To put a group in the middle, list the preset down to that place, then the group, then `"..."`: see the
[recipes](../presets.md#recipes). `ordnung check --show-settings FILE` prints the order written out.

## Examples

??? example "A module"

    ```toml
    [tool.ordnung.module]
    group-order = ["import", "constant", "function", "private-function", "class", "main-block"]
    ```

    === "Before"

        ```python
        import json


        class Store:
            pass


        def _read(path):
            return json.loads(path.read_text())


        def load(path):
            return Store()


        LIMIT = 100
        ```

    === "After"

        ```python
        import json

        LIMIT = 100


        def load(path):
            return Store()


        def _read(path):
            return json.loads(path.read_text())


        class Store:
            pass
        ```

    `_read` is private: `private-function` takes it, after the public functions. See [Private members](private.md).

??? example "A class"

    ```toml
    [tool.ordnung.class]
    group-order = ["field", "property", "method"]
    ```

    === "Before"

        ```python
        class Order:
            def add(self, item):
                self.items.append(item)

            def __repr__(self):
                return f"Order({self.total})"

            @property
            def total(self):
                return sum(self.items)

            def remove(self, item):
                self.items.remove(item)

            items: list[int]
        ```

    === "After"

        ```python
        class Order:
            items: list[int]

            @property
            def total(self):
                return sum(self.items)

            def add(self, item):
                self.items.append(item)

            def __repr__(self):
                return f"Order({self.total})"

            def remove(self, item):
                self.items.remove(item)
        ```

    `__repr__` is a `dunder-method`, not listed, so it goes with `method`.

## Rules

| Rule | |
| --- | --- |
| several groups match a member | a group of your own wins over a built-in one; of built-in ones, the deepest |
| inside a group | the order of the source, or by name with [`sort`](../guide/settings.md#sort) |
| a group listed twice | a mistake; a group you list is no longer in `"..."` |

## See also

- [Private members](private.md): entries for private members, such as `private-method`.
- [Groups of your own](groups.md) and [nested orders](nested-orders.md): more entries for an order.
- [The built-in groups](../reference/groups.md): every group and its subgroups.
