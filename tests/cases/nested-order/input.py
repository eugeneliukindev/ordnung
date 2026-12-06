class Point:
    """A point."""

    def b_method(self):
        pass

    def __repr__(self):
        return "Point"

    @property
    def size(self):
        return 1

    def __call__(self):
        pass

    def a_method(self):
        pass

    def check_size(self):
        pass

    @classmethod
    def origin(cls):
        return cls()

    def __init__(self):
        self.x = 0

    x: int
