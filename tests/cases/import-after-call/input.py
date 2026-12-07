import pytest

glide = pytest.importorskip("glide")

from app.glide import Backend


def make():
    return Backend(glide.Config())


LIMIT = 1
