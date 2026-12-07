# Private members

A name tells who may use a member: `_check` is private, `__secret` is mangled. By default a private member stays in its
[group](how-it-works.md), next to the public ones: a private property is a property. To give private members an entry
of their own, list one of these in a `group-order`:

| Name | Takes | Of |
| --- | --- | --- |
| `private-<group>`, such as `private-property` | `_x` and `__x` | that group |
| `mangled-<group>`, such as `mangled-method` | `__x` | that group, in a class |
| `private` | `_x`, `__x` and `_x_` | any group with no `private-<group>` listed |
| `mangled` | `__x` | any group with no `private-<group>` listed |

There is no `public-<group>`: once its private members are taken, `property` holds the public ones.

## Config

```toml
[tool.ordnung.class]
group-order = [
    "field",
    "property",
    "private-property",  # the private properties, right after the public ones
    "method",
    "dunder-method",
    "*",
    "private",           # each other private member: `_check`
    "mangled",           # each other mangled member: `__secret`
]
```

The same names stand in the `group-order` of a module, of an [order of some classes](some-classes.md) and of an
[override for some files](some-files.md).

## Listed or not

!!! warning "Listing a private group moves members"

    List `private-property`, and it takes the private properties: they go where it stands. Leave it out, and they
    stay in `property`, among the public ones.

=== "`private-property` left out"

    ```toml
    [tool.ordnung.class]
    group-order = ["property", "method"]
    ```

    ```python
    class Order:
        @property
        def total(self):
            return 0

        @property
        def _cache(self):
            return {}

        def add(self, item):
            pass
    ```

=== "`private-property` listed"

    ```toml
    [tool.ordnung.class]
    group-order = ["property", "method", "private-property"]
    ```

    ```python
    class Order:
        @property
        def total(self):
            return 0

        def add(self, item):
            pass

        @property
        def _cache(self):
            return {}
    ```

A private member goes to the first of these the order lists:

1. a [group of your own](groups.md) it matches;
2. `mangled-<its group>` for `__x`, then `private-<its group>`;
3. `mangled` for `__x`, then `private`;
4. its group, as if no private entry were listed.

Its group is the deepest one listed, as in [the order of groups](group-order.md): `private-method` does not take a
private property while `property` is listed.

## Private inside its group

A [nested order](nested-orders.md) puts the private members at the end of their group. `*` inside stands for the rest
of the group: the public ones.

```toml
[tool.ordnung.class]
group-order = [
    "field",
    { group = "property", group-order = ["*", "private-property"] },
    { group = "method", group-order = ["*", "private-method", "mangled-method"] },
    "dunder-method",
    "*",
]
```

## Rules

- `private-<group>` stands below each group whose members have names: not below `docstring`, the imports,
  `main-block`, or the groups of `__x__` and `_x_` names. In a module `__x` is no mangled name, so there is no
  `mangled-<group>`; `private-<group>` takes it.
- `_x_`, such as `_missing_`, has groups of its own, `sunder-method` and `sunder-variable`: listed, they take it before
  `private` does.
- `private` and `mangled` take members of every group, so they stand in no nested order.
- The filter `visibility` of [a group of your own](groups.md) tells `public`, `private`, `mangled`, `dunder` and
  `sunder` apart.

## See also

- [The order of groups](group-order.md): which group a member is of.
- [Presets](../presets.md): where each preset puts private members.
- [Built-in groups](../reference/groups.md): each group and the private ones below it.
