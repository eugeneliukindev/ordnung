class Order:
    price: int
    quantity: int

    @property
    def is_bulk(self):
        return self.quantity >= 10

    def total(self):
        return self.price * self.quantity
