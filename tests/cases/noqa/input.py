class Order:
    def save(self):
        pass

    @property
    def total(self):  # noqa: ORD002 - the total reads best below save
        return 0

    def load(self):
        pass

    @property
    def title(self):  # noqa: WPS231 - a code of another linter leaves it to ordnung
        return ""

    def check(self):
        pass

    LIMIT = 1  # noqa: E501, ORD002

    def close(self):
        pass

    @staticmethod  # noqa
    def parse(text):
        return text
