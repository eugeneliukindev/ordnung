# Pydantic

Place model configuration and fields above validators, serializers and computed fields.

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability } **Enabled by default**

## Detection

A Pydantic `BaseModel`, `RootModel` or `pydantic_settings.BaseSettings` base selects this order.
A Pydantic dataclass uses the [dataclass order](dataclass.md).

## Configuration

The `ordnung` preset already includes `"pydantic"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"pydantic"` explicitly.

## Default order

Use `class.orders.pydantic.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "name:model_config", "constant", "class-variable", "field",
    "private-attribute", "name:model_post_init", "validator", "serializer",
    "computed-field", "classmethod", "staticmethod", "abstract-method", "property",
    "method", "dunder-method", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `name:model_config` | Model configuration by name | `model_config = ConfigDict(...)` |
| `field` | Public annotation excluding `ClassVar` and `model_config` | `price: int` |
| `private-attribute` | Private model state | `_cache = PrivateAttr(default=0)` |
| `name:model_post_init` | Initialization hook by name | `def model_post_init(self, context)` |
| `validator` | `field_validator`, `model_validator`, `validator` or `root_validator` | `@field_validator("price")` |
| `serializer` | `field_serializer` or `model_serializer` | `@field_serializer("price")` |
| `computed-field` | Pydantic computed field | `@computed_field` |

</div>

## Formatting example

The fields come first. The validator and its two decorators move as one unit above `total`.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="inputs.py" }
    --8<-- "docs-pydantic/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="inputs.py" hl_lines="5 6 8 9 10"
    --8<-- "docs-pydantic/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff inputs.py"
    --8<-- "docs-pydantic/change.diff"
    ```

Copy **Before** to `inputs.py` and preview the change.

```sh { .copy }
ordnung format --diff inputs.py
```

## Complete annotated example

Save this example as `inputs.py`. The comments show the group selected for each declaration.

```python { .copy }
from abc import abstractmethod
from typing import ClassVar

from pydantic import BaseModel, ConfigDict, PrivateAttr, computed_field, field_serializer, field_validator


class OrderInput(BaseModel):  # class - uses the pydantic order
    """Incoming order data."""  # docstring - describes the input model

    model_config = ConfigDict(extra="forbid")  # name:model_config - exact Pydantic config name

    LIMIT: ClassVar[int] = 100  # constant - fixed class limit

    defaults: ClassVar[dict] = {}  # class-variable - shared model settings

    number: int  # field - input validated by Pydantic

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
ordnung groups inputs.py
```

Look for `order pydantic` on the class line. The report lists declarations in source order.

## Limitations

A validator also decorated with `@classmethod` still matches `validator`. A computed field
with `@property` matches `computed-field`. For a project base imported from another file,
use a [class rule](../reference/filters.md#class-rule) if the model is not detected.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.pydantic`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
