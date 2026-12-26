# SQLAlchemy

Separate mapped columns, relationships and ORM hooks from ordinary class attributes.

[Changed in 0.6](../advanced/migration.md#update-group-names){ .availability } **Disabled by default**

## Detection

The order recognizes `DeclarativeBase`, `DeclarativeBaseNoMeta`, `MappedAsDataclass`,
`Base` and qualified names ending in `.Base`. Decorators ending in `.mapped` or
`.mapped_as_dataclass` also match.

## Configuration

Enable `sqlalchemy` alongside the default orders. Try the first example before and after enabling the order.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    builtin = ["...", "sqlalchemy"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    builtin = ["...", "sqlalchemy"]
    ```

## Default order

Use `class.orders.sqlalchemy.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "dunder-variable", "constant", "column", "relationship",
    "class-variable", "attribute", "nested-class", "declared-attribute",
    "validator", "hybrid", "classmethod", "staticmethod", "abstract-method",
    "property", "method", "dunder-method", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `column` | Bare `Mapped` annotation or a column expression such as `mapped_column`, `Column`, `column_property`, `composite` or `synonym` | `price: Mapped[int]` |
| `relationship` | `relationship` or `association_proxy` | `lines = relationship()` |
| `declared-attribute` | `declared_attr` and its variants | `@declared_attr.directive` |
| `validator` | SQLAlchemy validation hook | `@validates("price")` |
| `hybrid` | `hybrid_property`, `hybrid_method` or a decorator matching `*.inplace.*` | `@hybrid_property` |
| `attribute` | Plain class setting | `label = "orders"` |

</div>

## Formatting example

Without this integration, `label` and the mapped columns belong to the same
`attribute` group. The formatter leaves this file alone. Enable SQLAlchemy to put
the mapped columns first while keeping their relative order.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="records.py" }
    --8<-- "docs-sqlalchemy/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="records.py" hl_lines="11 12 13 15"
    --8<-- "docs-sqlalchemy/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff records.py"
    --8<-- "docs-sqlalchemy/change.diff"
    ```

Copy **Before** to `records.py`. Run these commands once without the configuration
and again after saving it. Watch `price` change from `attribute` to `column` in the report.

```sh { .copy }
ordnung groups records.py
ordnung format --diff records.py
```

## Complete annotated example

Save this example as `records.py`. The comments show the group selected for each declaration.

```python { .copy }
from abc import abstractmethod
from typing import ClassVar

from sqlalchemy import Integer
from sqlalchemy.ext.hybrid import hybrid_property
from sqlalchemy.orm import Mapped, declared_attr, mapped_column, relationship, validates

from shop_db import Base


class OrderRecord(Base):  # class - uses the sqlalchemy order
    """An order in SQLAlchemy."""  # docstring - describes the mapped class

    __tablename__ = "orders"  # dunder-variable - table name

    LIMIT: ClassVar[int] = 100  # constant - fixed model limit

    number: Mapped[int] = mapped_column(Integer, primary_key=True)  # column - mapped column

    note: Mapped[str]  # column - annotation without an explicit assignment

    lines: Mapped[list["Line"]] = relationship()  # relationship - related rows

    table_options: ClassVar[dict] = {}  # class-variable - shared options

    cache_enabled = True  # attribute - plain class setting

    class Options: ...  # nested-class - a nested declaration

    @declared_attr.directive
    def __mapper_args__(cls): ...  # declared-attribute - supplies mapper options

    @validates("note")
    def check_note(self, key, value): ...  # validator - checks an assigned value

    @hybrid_property
    def doubled(self): ...  # hybrid - usable on an instance or in a SQL expression

    @classmethod
    def sample(cls): ...  # classmethod - factory for an example record

    @staticmethod
    def parse_line(text): ...  # staticmethod - helper without self or cls

    @abstractmethod
    def export(self): ...  # abstract-method - recognized by the decorator

    @property
    def label(self): ...  # property - instance-only value

    def submit(self): ...  # method - works with the mapped instance

    def __repr__(self): ...  # dunder-method - debugging representation

    type Identifier = int  # * - other declarations
```

```sh { .copy }
ordnung groups records.py
```

Look for `order sqlalchemy` on the class line. The report lists declarations in source order.

## Limitations

A base named `Base` can belong to another library. Use a [class rule](../advanced/orders.md#choose-integrations)
or [file override](../advanced/files.md) to limit detection. Column detection requires the
SQLAlchemy order. A `Mapped` annotation with `relationship()` belongs to `relationship`.
[Declaration order](../advanced/safety.md#declaration-order) protects interleaved annotated columns and relationships.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.sqlalchemy`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
