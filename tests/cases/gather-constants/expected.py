import os

START = 1
STOP = 2
# The end is inclusive.
END = 3

DEFAULT = 42


class Range:
    LOW = 1
    HIGH = 10

    def span(self):
        return self.HIGH - self.LOW


def run():
    return START + END
