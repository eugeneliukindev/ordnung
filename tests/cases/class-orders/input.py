import enum

from django.db import models


class User(models.Model):
    def save(self):
        pass

    def __str__(self):
        return self.name

    name = models.CharField()
    email = models.CharField()
    objects = UserManager()

    class Meta:
        ordering = ["name"]


class Color(enum.Enum):
    def describe(self):
        return self.name

    _ignore_ = ["x"]
    RED = 1


class TestUser:
    def test_save(self):
        pass

    def test_load(self):
        pass


class Plain:
    def run(self):
        pass

    LIMIT = 1
