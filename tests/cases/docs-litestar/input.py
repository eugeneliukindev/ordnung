from litestar import Controller, get


class OrdersController(Controller):
    path = "/orders"

    def total(self, price, quantity):
        return price * quantity

    @get("/total", sync_to_thread=False)
    def get_total(self, price: int, quantity: int) -> int:
        return self.total(price, quantity)
