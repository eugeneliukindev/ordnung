from msgspec import Struct


class Line(Struct):
    def total(self):
        return self.price * self.quantity

    def __post_init__(self):
        if self.quantity < 1:
            raise ValueError("Invalid quantity")

    price: int
    quantity: int
