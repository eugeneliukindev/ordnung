from attrs import define, field


@define
class Line:
    def total(self):
        return self.price * self.quantity

    price: int
    quantity: int = field(default=1)
