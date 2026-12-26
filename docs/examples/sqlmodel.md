# SQLModel

The `sqlmodel` order shares Pydantic's hooks and adds `relationship` for `Relationship()`.
Look for the difference between `number` and `lines` in the output.

Save the Python example as `records.py`. Run `ordnung groups records.py` and look for
`class OrderRecord (order sqlmodel)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
