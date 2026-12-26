from rest_framework import serializers


class LineSerializer(serializers.Serializer):
    def create(self, validated_data):
        return dict(validated_data)

    quantity = serializers.IntegerField()

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Invalid quantity")
        return value
