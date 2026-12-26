# Django

Place model fields, managers and metadata above model methods.

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability } **Enabled by default**

## Detection

A base of `django.db.models.Model` or `django.db.models.base.Model` selects this order.

## Configuration

The `ordnung` preset already includes `"django"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"django"` explicitly.

## Default order

Use `class.orders.django.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "field", "manager", "attribute", "nested-class", "dunder-method",
    "name:save", "name:get_absolute_url", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `field` | A call ending in `Field` or a Django `ForeignKey` call | `price = models.IntegerField()` |
| `manager` | Names ending in `Manager`, `.as_manager` or `.from_queryset` | `objects = models.Manager()` |
| `attribute` | Ordinary settings | `label = "orders"` |
| `nested-class` | Inner classes including `Meta` | `class Meta:` |
| `name:save` | Persistence hook | `def save(self, *args, **kwargs)` |
| `name:get_absolute_url` | URL hook | `def get_absolute_url(self)` |

</div>

## Formatting example

The model fields and the nested `Meta` class move above `total`. The order of the fields stays intact.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="models.py" }
    --8<-- "docs-django/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="models.py" hl_lines="5 6 8 9"
    --8<-- "docs-django/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff models.py"
    --8<-- "docs-django/change.diff"
    ```

Copy **Before** to `models.py` and preview the change.

```sh { .copy }
ordnung format --diff models.py
```

## Complete annotated example

Save this example as `models.py`. The comments show the group selected for each declaration.

```python { .copy }
from django.db import models


class OrderModel(models.Model):  # class - uses the django order
    """An order in Django."""  # docstring - describes the Django model

    number = models.IntegerField()  # field - an unannotated model field

    objects = models.Manager()  # manager - queries for the model

    label = "orders"  # attribute - plain class setting

    class Meta: ...  # nested-class - model metadata

    def __str__(self): ...  # dunder-method - text representation

    def save(self, *args, **kwargs): ...  # name:save - explicit save position

    def get_absolute_url(self): ...  # name:get_absolute_url - URL hook

    def submit(self): ...  # * - other model operations
```

```sh { .copy }
ordnung groups models.py
```

Look for `order django` on the class line. The report lists declarations in source order.

## Limitations

Field detection uses the factory name. A custom factory such as `make_price()` will not
match by suffix. The `nested-class` group includes all nested classes. Use `name:Meta`
to position only the metadata class.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.django`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
