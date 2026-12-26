from dataclasses import dataclass


@dataclass
class Order:
    def total(self):
        return self.price * self.quantity

    price: int
    quantity: int = 1
