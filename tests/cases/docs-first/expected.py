from dataclasses import dataclass


@dataclass
class Order:
    number: int
    price: int
    quantity: int

    def total(self):
        return self.price * self.quantity
