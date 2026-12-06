import enum


class Ordinal(enum.Enum):
    @staticmethod
    def _generate_next_value_(name, start, count, last_values):
        return count

    SECOND = enum.auto()
    FIRST = enum.auto()

    def describe(self):
        return self.name
