from dataclasses import dataclass


@dataclass
class Order:
    price: int
    quantity: int = 1

    def total(self):
        return self.price * self.quantity
