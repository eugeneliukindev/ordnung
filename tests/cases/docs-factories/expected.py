class Order:
    def __init__(self, number="", customer=""):
        self.number = number
        self.customer = customer

    @classmethod
    def from_csv(cls, line):
        return cls(*line.split(","))

    @classmethod
    def empty(cls):
        return cls()
