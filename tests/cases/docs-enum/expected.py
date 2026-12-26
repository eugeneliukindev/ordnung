from enum import Enum


class Status(Enum):
    OPEN = 1
    CLOSED = 2

    def label(self):
        return self.name.lower()
