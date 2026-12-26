class Order:
    price: int
    quantity: int

    def total(self):
        return self.price * self.quantity

    @property
    def is_bulk(self):
        return self.quantity >= 10
