import typing

type Mode = typing.Literal["a", "b"]

LIMIT = 1
NAME = "x"


class Point:
    __slots__ = ("x", "y")
    x: int
    y: int


def run():
    pass
