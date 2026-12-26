# SQLAlchemy

Enable this order to match declarative models, including classes that inherit from a project
base named `Base`. Here `shop_db.Base` stands for that base. A hybrid property goes to `hybrid`,
while an ordinary property goes to `property`.

Automatic matching also recognizes `@registry.mapped` and `@registry.mapped_as_dataclass`.
Since `Base` is a broad name, you can leave automatic selection off and
[match just your database base class](../advanced/orders.md) with a rule.

| Declaration | Selected group |
| --- | --- |
| `number: Mapped[int]` | `column` |
| `number = mapped_column(Integer)` | `column` |
| `lines: Mapped[list[Line]] = relationship()` | `relationship` |
| `label = "orders"` | `attribute` |

[Declaration order](../advanced/safety.md#declaration-order) takes priority when annotated
columns and relationships are interleaved.

Save this configuration as `ordnung.toml` beside `records.py`.

```toml
[class]
builtin = ["...", "sqlalchemy"]
```

Save the Python example as `records.py`. Run `ordnung groups records.py` and look for
`class OrderRecord (order sqlalchemy)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
