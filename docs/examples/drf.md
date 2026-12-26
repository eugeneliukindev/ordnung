# Django REST framework

The `drf` order recognizes calls to field factories such as `IntegerField()`
and recognizes validators by name. Both `validate_number` and `validate` match.

Save this as `serializers.py` and run `ordnung groups serializers.py`.

```python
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
