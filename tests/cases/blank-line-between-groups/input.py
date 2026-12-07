import typing

LIMIT = 1
NAME = "x"


def run():
    pass


type Mode = typing.Literal["a", "b"]


class Point:
    x: int
    y: int
    __slots__ = ("x", "y")
