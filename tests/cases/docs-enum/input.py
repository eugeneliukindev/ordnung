from enum import Enum


class Status(Enum):
    OPEN = 1

    def label(self):
        return self.name.lower()

    CLOSED = 2
