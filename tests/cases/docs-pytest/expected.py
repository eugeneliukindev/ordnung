class TestOrder:
    def setup_method(self):
        self.price = 4
        self.quantity = 3

    def test_total(self):
        assert self.price * self.quantity == 12
