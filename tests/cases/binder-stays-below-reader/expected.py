SIZE = len("ab")


class Proxy:
    @property
    def _parent(self):
        return 1

    @property
    def property(self):
        return 2

    def run(self):
        pass


def make():
    return len("a")


def len(text):
    return 0
