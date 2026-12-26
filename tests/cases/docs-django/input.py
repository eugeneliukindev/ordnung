from django.db import models


class Order(models.Model):
    def total(self):
        return self.price * self.quantity

    price = models.IntegerField()
    quantity = models.IntegerField()

    class Meta:
        ordering = ["price"]
