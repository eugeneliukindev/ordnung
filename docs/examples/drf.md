# Django REST framework

Keep serializer fields and validation methods above creation and update hooks.

[Added in 0.6](../help/changelog.md#06){ .availability } **Enabled by default**

## Detection

The `drf` order recognizes `Serializer`, `ModelSerializer`, `HyperlinkedModelSerializer`
and `ListSerializer` from `rest_framework.serializers`.

## Configuration

The `ordnung` preset already includes `"drf"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"drf"` explicitly.

## Default order

Use `class.orders.drf.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "field", "attribute", "nested-class", "validator",
    "name:create", "name:update", "name:to_representation", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | Field factory call, using the [Django rules](django.md#groups) | `number = serializers.IntegerField()` |
| `nested-class` | Inner classes, including serializer metadata | `class Meta:` |
| `validator` | Method named `validate` or matching `validate_*` | `def validate_number(self, value)` |
| `name:create` | Creation hook | `def create(self, validated_data)` |
| `name:update` | Update hook | `def update(self, instance, validated_data)` |
| `name:to_representation` | Output hook | `def to_representation(self, instance)` |

</div>

## Formatting example

The serializer field comes first, followed by its validation method. `create` moves below both.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="serializers.py" }
    --8<-- "docs-drf/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="serializers.py" hl_lines="5 7"
    --8<-- "docs-drf/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff serializers.py"
    --8<-- "docs-drf/change.diff"
    ```

Copy **Before** to `serializers.py` and preview the change.

```sh { .copy }
ordnung format --diff serializers.py
```

## Complete annotated example

Save this example as `serializers.py`. The comments show the group selected for each declaration.

```python { .copy }
from rest_framework import serializers


class OrderSerializer(serializers.ModelSerializer):  # class - uses the drf order
    """Data accepted from a customer."""  # docstring - describes the serializer

    number = serializers.IntegerField()  # field - serializer field

    label = "orders"  # attribute - plain class setting

    class Meta: ...  # nested-class - serializer configuration

    def validate_number(self, value): ...  # validator - checks one field
    def validate(self, attrs): ...  # validator - checks the whole object

    def create(self, validated_data): ...  # name:create - new record

    def update(self, instance, validated_data): ...  # name:update - existing record

    def to_representation(self, instance): ...  # name:to_representation - output

    def total(self): ...  # * - helper
```

```sh { .copy }
ordnung groups serializers.py
```

Look for `order drf` on the class line. The report lists declarations in source order.

## Limitations

The validator match uses the method name. A helper named `validate_cache` also matches.
A nested serializer call such as `ChildSerializer()` does not have the `Field` suffix.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.drf`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
