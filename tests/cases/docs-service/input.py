class OrderService:
    def validate(self, order):
        return order.total() > 0

    def submit(self, order):
        if self.validate(order):
            return order.total()
        raise ValueError("Empty order")
