class Point:
    """A point."""

    x: int

    def __init__(self):
        self.x = 0

    def __repr__(self):
        return "Point"

    def __call__(self):
        pass

    @classmethod
    def origin(cls):
        return cls()

    @property
    def size(self):
        return 1

    def check_size(self):
        pass

    def b_method(self):
        pass

    def a_method(self):
        pass
