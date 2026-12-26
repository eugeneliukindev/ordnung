from msgspec import Struct


class Line(Struct):
    price: int
    quantity: int

    def __post_init__(self):
        if self.quantity < 1:
            raise ValueError("Invalid quantity")

    def total(self):
        return self.price * self.quantity
