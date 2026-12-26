from dataclasses import dataclass


@dataclass
class Order:
    def total(self):
        return self.price * self.quantity

    number: int
    price: int
    quantity: int
