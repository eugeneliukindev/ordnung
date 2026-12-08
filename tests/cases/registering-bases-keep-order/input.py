from django.db import models


class _Draft:
    pass


class Stamped(models.Model):
    created = models.DateTimeField()


class Artist(Stamped):
    name = models.CharField(max_length=100)


class Author(models.Model):
    name = models.CharField(max_length=100)


AuthorManager = Author.objects
LIMIT = 10
