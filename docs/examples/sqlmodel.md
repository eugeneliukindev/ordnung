# SQLModel

Place SQLModel relationships after data fields and before Pydantic hooks.

[Added in 0.6](../help/changelog.md#06){ .availability } **Enabled by default**

## Detection

A base of `sqlmodel.SQLModel` or `sqlmodel.main.SQLModel` selects this order.
The `table=True` argument is optional.

## Configuration

The `ordnung` preset already includes `"sqlmodel"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"sqlmodel"` explicitly.

## Default order

Use `class.orders.sqlmodel.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "name:model_config", "constant", "class-variable", "field",
    "relationship", "private-attribute", "name:model_post_init", "validator",
    "serializer", "computed-field", "classmethod", "staticmethod", "abstract-method",
    "property", "method", "dunder-method", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | Public model annotation | `price: int` |
| `relationship` | SQLModel relationship expression | `lines: list[Line] = Relationship()` |
| `validator` | Pydantic field or model validator | `@field_validator("price")` |
| `serializer` | Pydantic field or model serializer | `@model_serializer` |
| `computed-field` | Pydantic computed field | `@computed_field` |

</div>

## Formatting example

The primary key stays above the other fields. All three move above the calculation.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="records.py" }
    --8<-- "docs-sqlmodel/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="records.py" hl_lines="5 6 7"
    --8<-- "docs-sqlmodel/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff records.py"
    --8<-- "docs-sqlmodel/change.diff"
    ```

Copy **Before** to `records.py` and preview the change.

```sh { .copy }
ordnung format --diff records.py
```

## Complete annotated example

Save this example as `records.py`. The comments show the group selected for each declaration.

```python { .copy }
from abc import abstractmethod
from typing import ClassVar

from pydantic import ConfigDict, PrivateAttr, computed_field, field_serializer, field_validator
from sqlmodel import Relationship, SQLModel


class OrderRecord(SQLModel):  # class - uses the sqlmodel order
    """Incoming order data."""  # docstring - describes the input model

    model_config = ConfigDict(extra="forbid")  # name:model_config - exact Pydantic config name

    LIMIT: ClassVar[int] = 100  # constant - fixed class limit

    defaults: ClassVar[dict] = {}  # class-variable - shared model settings

    number: int  # field - input validated by Pydantic

    lines: list["Line"] = Relationship()  # relationship - related records

    _source: str = PrivateAttr(default="web")  # private-attribute - internal state

    def model_post_init(self, context): ...  # name:model_post_init - initialization hook

    @field_validator("number")
    @classmethod
    def positive(cls, number): ...  # validator - validates one input field

    @field_serializer("number")
    def serialize_number(self, number): ...  # serializer - controls the output format

    @computed_field
    @property
    def reference(self) -> str: ...  # computed-field - included in serialized data

    @classmethod
    def sample(cls): ...  # classmethod - factory for sample input

    @staticmethod
    def parse_line(text): ...  # staticmethod - helper without self or cls

    @abstractmethod
    def validate_customer(self): ...  # abstract-method - subclasses supply a customer check

    @property
    def label(self): ...  # property - computed display value

    def submit(self): ...  # method - operation on validated data

    def __str__(self): ...  # dunder-method - text representation

    class Options: ...  # * - other declarations go last
```

```sh { .copy }
ordnung groups records.py
```

Look for `order sqlmodel` on the class line. The report lists declarations in source order.

## Limitations

SQLModel shares [Pydantic's hooks](pydantic.md#groups). Use `sqlmodel.Relationship` for the
SQLModel-specific match. The lowercase SQLAlchemy `relationship` has a separate
[SQLAlchemy order](sqlalchemy.md#groups). Annotated declarations retain their relative order.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.sqlmodel`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
