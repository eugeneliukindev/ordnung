from orders import Order
from services import OrderService


class TestOrder:
    def setup_method(self):
        self.order = Order(number=1, price=20, quantity=3)

    def test_submit(self):
        assert OrderService().submit(self.order) == 60
