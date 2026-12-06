class Order:
    def __secret(self):
        pass

    def _check(self):
        pass

    def __repr__(self):
        return "Order"

    def add(self, item):
        pass

    @property
    def _cache(self):
        return {}

    @property
    def total(self):
        return 0

    items: list[int]
