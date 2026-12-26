class Quote:
    @property
    def _cost(self):
        return self.unit_cost

    @property
    def total(self):
        return self.price * self.quantity

    @property
    def price(self):
        return self._cost + self.margin
