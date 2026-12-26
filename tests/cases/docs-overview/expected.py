class Order:
    price: int
    quantity: int

    def total(self):
        return self.price * self.quantity
