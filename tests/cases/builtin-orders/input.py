import enum

import pytest
from django.db import models


class Article(models.Model):
    def get_absolute_url(self):
        return f"/articles/{self.pk}/"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    class Meta:
        ordering = ["title"]

    title = models.CharField(max_length=100)
    objects = models.Manager()


class TestArticle:
    def test_save(self):
        pass

    def setup_method(self):
        pass

    @pytest.fixture
    def article(self):
        return Article()


class Color(enum.Enum):
    def describe(self):
        return self.name

    _ignore_ = ["x"]
    RED = 1
