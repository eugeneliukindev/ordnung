import pytest

glide = pytest.importorskip("glide")

from app.glide import Backend


LIMIT = 1


def make():
    return Backend(glide.Config())
