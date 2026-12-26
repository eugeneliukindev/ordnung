# Django

The `ordnung` preset recognizes `OrderModel` by its `models.Model` base.
Calls to `*Field`, `models.ForeignKey` and `models.OneToOneField` count as fields.
A plain setting like `label = "orders"` stays in `attribute`. Managers get a separate group.
The order also reserves positions for `save` and `get_absolute_url`.

Save the Python example as `models.py`. Run `ordnung groups models.py` and look for
`class OrderModel (order django)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
