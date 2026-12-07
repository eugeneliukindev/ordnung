class Proxy:
    @property
    def _parent(self):
        return 1

    def run(self):
        pass

    @property
    def property(self):
        return 2


def make():
    return len("a")


SIZE = len("ab")


def len(text):
    return 0
