class OrderRepository:
    def __init__(self):
        self.orders = {}

    def get(self, number):
        return self.orders[number]

    def add(self, order):
        self.orders[order.number] = order
