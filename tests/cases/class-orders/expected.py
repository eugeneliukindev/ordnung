import enum

from django.db import models


class Color(enum.Enum):
    _ignore_ = ["x"]
    RED = 1

    def describe(self):
        return self.name


class User(models.Model):
    name = models.CharField()
    email = models.CharField()
    objects = UserManager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self):
        pass


class TestUser:
    def test_load(self):
        pass

    def test_save(self):
        pass


class Plain:
    LIMIT = 1

    def run(self):
        pass
