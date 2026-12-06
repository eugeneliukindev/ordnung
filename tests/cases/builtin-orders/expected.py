import enum

import pytest
from django.db import models


class Color(enum.Enum):
    _ignore_ = ["x"]
    RED = 1

    def describe(self):
        return self.name


class Article(models.Model):
    title = models.CharField(max_length=100)
    objects = models.Manager()

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return f"/articles/{self.pk}/"


class TestArticle:
    @pytest.fixture
    def article(self):
        return Article()

    def setup_method(self):
        pass

    def test_save(self):
        pass
