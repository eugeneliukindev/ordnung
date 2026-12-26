# Built-in groups

Use a built-in group in [`module.order`](../reference/configuration.md#order) or
[`class.order`](../reference/configuration.md#class-order)
to move a whole kind of declaration.
For example, `field` selects model fields and `property` selects properties.
Use a [custom group](custom-groups.md) when you need a narrower condition such as a name pattern.

## Read the tree

Here is a small part of the [class hierarchy](../examples/class.md#class-groups).

```text
attribute
    class-variable
    field

method
    private-method
        mangled-method
```

A class variable can match `class-variable` and its parent `attribute`. The closest
listed group wins, even when the parent comes first.

## Split one group

In this dataclass, `number` is a constructor parameter and `currency` is shared.
To keep both declarations in source order, list only their parent.

```toml { .copy title="ordnung.toml" }
[class]
order = ["docstring", "attribute", "*"]
```

To put constructor parameters first, replace that order with this one.
`attribute` catches other attributes and `...` keeps the remaining preset groups.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-builtin/ordnung.toml"
```

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-builtin/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="6"
    --8<-- "docs-builtin/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-builtin/change.diff"
    ```

Save **Before** next to `ordnung.toml`. Compare the output with each configuration.

```sh { .copy }
ordnung groups orders.py
ordnung format --diff orders.py
```

The first configuration reports `attribute` twice and leaves the file alone.
The second reports `class-variable` and `field`. Only the second produces the patch above.

If you annotate `currency` as `ClassVar[str]`, both declarations now have annotations.
The [declaration order constraint](../advanced/safety.md#declaration-order) keeps them
in source order even when their groups request a different sequence.

## When several groups match

The first matching custom group or `name:` entry wins. Otherwise ordnung selects the most specific
listed kind. For example, `property` beats `private-method` for `@property def _total`.
Within a kind, a listed name variant takes priority. If two kinds are equally specific, a name
variant wins the tie, followed by the entry that appears earlier in `order`.

For example, `@classmethod` and `@abstractmethod` on the same method match two equally specific
groups. With `["classmethod", "abstract-method"]`, the method goes to `classmethod`.

For every built-in kind and name variant, see the [module](../examples/module.md) and
[class](../examples/class.md) group reference.
