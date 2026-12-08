# How it works

ordnung orders each module, and each class in it, on its own.

## Config

The whole model in a few lines:

```toml
[tool.ordnung.class]
group-order = ["field", "property", "handlers", "method", "*", "private"]  # the groups, top down

[tool.ordnung.class.groups]
handlers = { kind = ["method"], name = ["on_*"] }      # a group of your own
```

## Groups, simply

ordnung reads each member and gives it a group by how it is written:

```python
class User:
    LIMIT = 10  # constant
    name: str  # field

    @property
    def title(self):  # property
        return self.name.title()

    def save(self):  # method
        pass

    class Meta:  # nested-class
        table = "users"
```

`group-order` lists the groups top down. A member whose group is not listed goes where `"*"` stands, or last when
there is no `"*"`:

```toml
[tool.ordnung.class]
group-order = ["constant", "field", "*", "method"]
```

Here `class Meta` goes to `"*"`, between the fields and the methods. Inside one group, the members keep the order they
are written in. That is all most configs need; the rest of this page is how a group is picked when several fit.

## Three steps

| Step | What happens | Example |
| --- | --- | --- |
| 1 | each member goes into a group | `def total` with `@property` -> `property` |
| 2 | the groups go in the order of `group-order` | `["field", "property", "method"]` |
| 3 | the code wins over the order | a constant that depends on a class stays below it |

## The tree of groups

The groups form a tree. A member goes to the nearest group that [`group-order`](group-order.md) lists:

```text
method                    def x(self)
+-- classmethod           @classmethod
+-- property              @property
+-- dunder-method         def __x__
|   +-- lifecycle         __init__, __new__, ...
|   +-- representation    __repr__, __str__, ...
+-- ...
```

So the `title` of `User` above goes with the methods: `property` is not listed, but `method` above it in the tree is. With
`group-order = ["field", "method"]`, a property, `__repr__` and `_helper` all go to `method`. Add `"property"`, and
the properties get an entry of their own. All the groups: [The built-in groups](../reference/groups.md). Private members
get entries of their own, such as `private-method`: see [Private members](private.md).

## The code comes first

!!! tip

    `ordnung groups FILE` shows the group of each member, and why a member stays where its group does not put it.

!!! important

    The order never breaks the code. Here `DEFAULT_STATUS` is a constant, and constants go first, but it depends on `Status`
    at import, so it stays below it:

    ```python
    class Status(enum.Enum):
        NEW = "new"


    DEFAULT_STATUS = Status.NEW
    ```

    The full list is in [What ordnung never moves](../reference/safety.md).

## See also

- [The order of groups](group-order.md), [Private members](private.md), [Groups of your own](groups.md): each step in full.
- [What ordnung never moves](../reference/safety.md): every rule that keeps the code working.
