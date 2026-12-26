from django.db import models


class Order(models.Model):
    price = models.IntegerField()
    quantity = models.IntegerField()

    class Meta:
        ordering = ["price"]

    def total(self):
        return self.price * self.quantity
