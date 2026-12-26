class OrderService:
    def submit(self, order):
        if self.validate(order):
            return order.total()
        raise ValueError("Empty order")

    def validate(self, order):
        return order.total() > 0
