from attrs import define, field


@define
class Line:
    price: int
    quantity: int = field(default=1)

    def total(self):
        return self.price * self.quantity
