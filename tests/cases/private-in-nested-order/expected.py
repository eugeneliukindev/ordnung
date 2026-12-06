class Order:
    items: list[int]

    @property
    def total(self):
        return 0

    @property
    def _cache(self):
        return {}

    def add(self, item):
        pass

    def _check(self):
        pass

    def __secret(self):
        pass

    def __repr__(self):
        return "Order"
