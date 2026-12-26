# Define a group

Suppose you want factory methods together above the other class methods.
Define a filter and give the group a place in the order.

```toml
[tool.ordnung.class]
groups.factories = { kind = ["classmethod"], name = ["create_*", "from_*"] }
order = ["docstring", "attribute", "factories", "..."]
```

```python
class Order:
    number: int

    @classmethod
    def from_csv(cls, line): ...

    def from_cache(self): ...
```

Only `from_csv` matches both conditions. Values within one filter are alternatives.
A group needs at least one filter and a place in an order.

## Filters

Use these keys in the group definition.

| Field | Value |
| --- | --- |
| `kind` | built-in groups, with every group below them in the tree |
| `name` | globs of the name |
| `visibility` | `public`, `private`, `mangled`, `dunder`, `sunder` |
| `decorator` | globs of the full name of a decorator |
| `base` | globs of the full name of a direct base class (classes only) |
| `metaclass` | globs of the full name of the metaclass written on a class, `class A(metaclass=M)` (classes only) |
| `annotation` | globs of the full name of the annotation, such as `typing.ClassVar` or `sqlalchemy.orm.Mapped` |
| `value` | globs of the full name of what is called, subscripted or named on the right of an assignment, such as `sqlalchemy.orm.relationship` |
| `async` | `true` or `false` |
| `sort` | `"source"`, `"name"` or `"calls"`, in place of the `sort` of the config |

The first matching custom group or `name:` entry wins. Use the full imported name
for library objects, even when Python code imports an alias. Run `ordnung groups FILE`
to check the match.

Define shared class groups in `class.groups` and groups for one integration in
`class.orders.<name>.groups`. A local definition takes priority there.
Group names cannot reuse built-in group names.

Next, [sort members within a group](sorting.md).
