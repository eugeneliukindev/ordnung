import unittest

import pydantic
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property

from app.db import Base


class User(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    name: str
    email: str

    @pydantic.field_validator("name")
    @classmethod
    def strip(cls, name):
        return name.strip()

    def describe(self):
        return self.name


class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True)
    name = Column(String)

    @hybrid_property
    def title(self):
        return self.name.title()

    def __repr__(self):
        return self.name


class TestAccount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pass

    def setUp(self):
        self.account = Account()

    def test_save(self):
        pass
