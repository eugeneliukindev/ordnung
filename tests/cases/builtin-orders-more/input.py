import unittest

import pydantic
from sqlalchemy import Column, Integer, String
from sqlalchemy.ext.hybrid import hybrid_property

from app.db import Base


class User(pydantic.BaseModel):
    def describe(self):
        return self.name

    @pydantic.field_validator("name")
    @classmethod
    def strip(cls, name):
        return name.strip()

    name: str
    email: str
    model_config = pydantic.ConfigDict(frozen=True)


class Account(Base):
    def __repr__(self):
        return self.name

    @hybrid_property
    def title(self):
        return self.name.title()

    id = Column(Integer, primary_key=True)
    name = Column(String)
    __tablename__ = "accounts"


class TestAccount(unittest.TestCase):
    def test_save(self):
        pass

    def setUp(self):
        self.account = Account()

    @classmethod
    def setUpClass(cls):
        pass
