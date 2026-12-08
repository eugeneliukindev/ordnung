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

## `*`: the members of no group listed

Each member gets its group by how it is written: a constant, a field, a method, a nested class. `group-order` lists
the groups you care about; a member whose group is not listed, nor a group above it in [the tree](how-it-works.md#the-tree-of-groups),
goes to `"*"`. Without `"*"` in the list, those members go last.

```toml
[tool.ordnung.class]
group-order = ["constant", "field", "*", "method"]
```

=== "Before"

    ```python
    class Order:
        def add(self, item):
            self.items.append(item)

        class Meta:
            table = "orders"

        LIMIT = 10
        items: list[int]
    ```

=== "Without `*`"

    `group-order = ["constant", "field", "method"]`

    ```python
    class Order:
        LIMIT = 10
        items: list[int]

        def add(self, item):
            self.items.append(item)

        class Meta:
            table = "orders"
    ```

    No group listed takes `class Meta`: it goes last.

=== "With `*`"

    `group-order = ["constant", "field", "*", "method"]`

    ```python
    class Order:
        LIMIT = 10
        items: list[int]

        class Meta:
            table = "orders"

        def add(self, item):
            self.items.append(item)
    ```

    `class Meta` goes where `"*"` stands: between the fields and the methods.

- `"*"` is one place for all such members, whatever their groups: among them, [`sort`](#sort) orders them, as written
  by default.
- `group-order = ["*"]` puts every member in that one place: with `sort = "source"`, the default, nothing in the
  class moves. See [Some classes](some-classes.md#a-class-kept-as-written).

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

### What `"..."` writes out

`"..."` is replaced by the groups of the preset that the list does not name, in the order of the preset. With the
class order of [`ordnung`](../presets.md#ordnung):

=== "You write"

    ```toml
    [tool.ordnung.class]
    group-order = ["property", "..."]
    ```

=== "ordnung reads"

    ```toml
    [tool.ordnung.class]
    group-order = [
        "property",
        # "..." from here: the preset without "property", which is listed above
        "docstring",
        "dunder-variable",
        "constant",
        "class-variable",
        "field",
        "nested-class",
        "name:__init_subclass__",
        "name:__new__",
        "name:__init__",
        "name:__post_init__",
        "name:__call__",
        "name:__await__",
        "classmethod",
        "abstract-method",
        "method",
        "dunder-method",
        "staticmethod",
        "*",
        "private",
        "mangled",
    ]
    ```

`ordnung check --show-settings FILE` prints it so for any file.

=== "Before"

    ```python
    class Order:
        """An order of a shop."""

        def add(self, item):
            self.items.append(item)

        @property
        def total(self):
            return sum(self.items)

        LIMIT = 10
    ```

=== "The preset as it is"

    `group-order = ["..."]`

    ```python
    class Order:
        """An order of a shop."""

        LIMIT = 10

        @property
        def total(self):
            return sum(self.items)

        def add(self, item):
            self.items.append(item)
    ```

=== "`property` moved up"

    `group-order = ["docstring", "property", "..."]`

    ```python
    class Order:
        """An order of a shop."""

        @property
        def total(self):
            return sum(self.items)

        LIMIT = 10

        def add(self, item):
            self.items.append(item)
    ```

    `property` goes up, above the constant; the docstring stays first, as it always does.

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

## `sort`

```toml
[tool.ordnung]
sort = "name"
```

| Value | Inside a group |
| --- | --- |
| `"source"` | as written; the default |
| `"name"` | by name |
| `"calls"` | each member right above what it calls, as a newspaper reads: the story, then the details |

- A [group of your own](groups.md) and a [nested order](nested-orders.md) can set their own `sort`.
- Fields always keep their order.

??? example "One group with each value"

    Four functions of one group, `function`:

    === "source"

        ```python
        def report(orders):
            return render(total(orders))


        def render(amount):
            return f"{amount:.2f}"


        def archive(orders):
            orders.clear()


        def total(orders):
            return sum(orders)
        ```

        As written: nothing moves.

    === "name"

        ```python
        def archive(orders):
            orders.clear()


        def render(amount):
            return f"{amount:.2f}"


        def report(orders):
            return render(total(orders))


        def total(orders):
            return sum(orders)
        ```

    === "calls"

        ```python
        def report(orders):
            return render(total(orders))


        def render(amount):
            return f"{amount:.2f}"


        def total(orders):
            return sum(orders)


        def archive(orders):
            orders.clear()
        ```

        `report` calls `render` and `total`, so they go right below it; `archive` calls none of them and goes last.

    With `"calls"`:

    - It counts calls inside one group: with `private-function` listed, `_read` stays among the private functions.
    - In a class a method calls another by `self`, `cls` or the name of the class.
    - Members that call each other in a ring keep the order of the source among them.
    - What a member depends on as the module is imported still goes above it: see
      [What ordnung never moves](../reference/safety.md).

## Rules

| Rule | |
| --- | --- |
| several groups match a member | a group of your own wins over a built-in one; of built-in ones, the deepest |
| inside a group | the order of the source, or by name with [`sort`](#sort) |
| a group listed twice | a mistake; a group you list is no longer in `"..."` |

## See also

- [Private members](private.md): entries for private members, such as `private-method`.
- [Groups of your own](groups.md) and [nested orders](nested-orders.md): more entries for an order.
- [The built-in groups](../reference/groups.md): every group and its subgroups.
