from django.db import models


LIMIT = 10


class Stamped(models.Model):
    created = models.DateTimeField()


class Artist(Stamped):
    name = models.CharField(max_length=100)


class Author(models.Model):
    name = models.CharField(max_length=100)


AuthorManager = Author.objects


class _Draft:
    pass
