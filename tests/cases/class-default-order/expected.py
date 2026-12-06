class User:
    TIMEOUT = 10
    """How long a save may take."""

    name: str

    def __init__(self, name):
        self.name = name

    @classmethod
    def load(cls):
        return cls("x")

    @property
    def title(self):
        return self.name

    @title.setter
    def title(self, value):
        self.name = value

    def save(self):
        pass

    def __repr__(self):
        return self.name

    # checks the name
    def _check(self):
        pass
