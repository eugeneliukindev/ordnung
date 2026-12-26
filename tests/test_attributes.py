from __future__ import annotations

import re
from typing import TYPE_CHECKING

import pytest
from click.testing import CliRunner

from ordnung._internal.cli.commands import commands

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        pytest.param(
            "class Record:\n    age: int = 18\n    count = 0\n    copy = count\n    name: Unknown\n",
            {"age": "attribute", "count": "attribute", "copy": "attribute", "name": "attribute"},
            id="ordinary-declarations",
        ),
        pytest.param(
            "from dataclasses import dataclass, InitVar, KW_ONLY, field\n"
            "@dataclass\nclass Record:\n    name: str\n    age: int = 18\n    count = 0\n"
            "    token: InitVar[str] = ''\n    _: KW_ONLY\n    tags: list = field(init=False)\n",
            {
                "name": "field",
                "age": "field",
                "count": "class-variable",
                "token": "attribute",
                "_": "attribute",
                "tags": "field",
            },
            id="dataclass-markers",
        ),
        pytest.param(
            "from typing import ClassVar as CV, Annotated as A\nShared = CV\nAlias = Shared\n"
            "class Record:\n    name: A[str, CV]\n    total: Alias[int]\n"
            "    limit: A[CV[int], 'shared']\n    count: 'CV[int]'\n",
            {"name": "attribute", "total": "class-variable", "limit": "class-variable", "count": "class-variable"},
            id="metadata-is-not-a-qualifier",
        ),
        pytest.param(
            "from typing import ClassVar\nAlias = ClassVar\nAlias = list\nclass Record:\n    count: Alias[int]\n",
            {"count": "attribute"},
            id="ambiguous-alias",
        ),
        pytest.param(
            "from dataclasses import dataclass\nfrom typing import Annotated, ClassVar\n"
            "@dataclass\nclass Record:\n    count: Annotated[ClassVar[int], 'tag'] = 1\n",
            {"count": "field"},
            id="dataclass-examines-outer-type",
        ),
        pytest.param(
            "from pydantic import BaseModel\nclass Parent(BaseModel): ...\nclass Child(Parent): ...\n"
            "class Record(Child):\n    _cache: int = 0\n    title: str\n",
            {"_cache": "private-attribute", "title": "field"},
            id="inherited-pydantic",
        ),
        pytest.param(
            "import attr\n@attr.s(auto_attribs=False)\nclass Record:\n    size: int = 0\n    title: str = attr.ib()\n",
            {"size": "class-variable", "title": "field"},
            id="explicit-attrs",
        ),
        pytest.param(
            "import attr\n@attr.s(auto_attribs=True)\nclass Record:\n    size: int = 0\n",
            {"size": "field"},
            id="annotated-attrs",
        ),
        pytest.param(
            "from attrs import define as model\n@other(auto_attribs=False)\n@model\nclass Record:\n    size: int\n",
            {"size": "field"},
            id="ignore-unrelated-attrs-option",
        ),
        pytest.param(
            "from attr import s as model\n@model\n@other(auto_attribs=True)\nclass Record:\n    size: int\n",
            {"size": "class-variable"},
            id="ignore-unrelated-attr-option",
        ),
        pytest.param(
            "from enum import Enum, nonmember\nclass Record(Enum):\n"
            "    RED = 1\n    BLUE = 2\n    ALIAS = RED\n    other = nonmember(3)\n",
            {"RED": "enum-member", "BLUE": "enum-member", "ALIAS": "enum-member", "other": "*"},
            id="enum-values-and-aliases",
        ),
        pytest.param(
            "from enum import Enum, member as register, nonmember\nclass Record(Enum):\n"
            "    _ignore_ = ['temp']\n    temp = 1\n    __cache = 2\n"
            "    @register\n    def action(): ...\n    @register\n    class Nested: ...\n"
            "    @nonmember\n    @register\n    def skipped(): ...\n",
            {
                "_ignore_": "name:_ignore_",
                "temp": "*",
                "__cache": "*",
                "action": "enum-member",
                "Nested": "enum-member",
                "skipped": "*",
            },
            id="enum-decorators-and-exclusions",
        ),
        pytest.param(
            "from enum import Enum\nclass Record(Enum):\n"
            "    _ignore_: str = 'first, second'\n    first = 1\n    second = 2\n    RED = 3\n",
            {"_ignore_": "name:_ignore_", "first": "*", "second": "*", "RED": "enum-member"},
            id="enum-annotated-ignore",
        ),
        pytest.param(
            "from enum import Enum\nclass Record(Enum):\n    _ignore_ = names()\n    RED = 3\n",
            {"_ignore_": "name:_ignore_", "RED": "enum-member"},
            id="enum-dynamic-ignore",
        ),
        pytest.param(
            "from django.db import models\nclass Record(models.Model):\n"
            "    enabled = True\n    factory = models.CharField\n    owner = models.ForeignKey(User, on_delete=models.CASCADE)\n",
            {"enabled": "attribute", "factory": "attribute", "owner": "field"},
            id="django-factory",
        ),
    ],
)
def test_attribute_groups(tmp_path: Path, source: str, expected: dict[str, str]) -> None:
    path = tmp_path / "example.py"
    path.write_text(source)
    config = tmp_path / "ordnung.toml"
    config.write_text('class.order = ["...", "field"]')

    result = CliRunner().invoke(commands, ["groups", "--config", str(config), str(path)])

    assert result.exit_code == 0, result.stderr
    members = result.stdout.split("  class Record", 1)[1]
    assert {name: group for group, name in re.findall(r"^\s*\d+\s+(\S+)\s+(\w+)", members, re.MULTILINE)} == expected


@pytest.mark.parametrize(
    "header",
    [
        pytest.param("from dataclasses import dataclass\n@dataclass\nclass Record:", id="dataclass"),
        pytest.param("import msgspec\nclass Record(msgspec.Struct):", id="msgspec"),
    ],
)
def test_model_inherits_user_order(tmp_path: Path, header: str) -> None:
    config = tmp_path / "ordnung.toml"
    config.write_text('class.order = ["method", "attribute"]')
    path = tmp_path / "example.py"
    path.write_text(f"{header}\n    title: str\n\n    def show(self): ...\n")

    result = CliRunner().invoke(commands, ["format", str(path)])

    assert result.exit_code == 0, result.stderr
    assert path.read_text().endswith("    def show(self): ...\n\n    title: str\n")


def test_legacy_preset_exports_canonical_name(tmp_path: Path) -> None:
    config = tmp_path / "ordnung.toml"
    config.write_text('preset = "pep8"')

    result = CliRunner().invoke(commands, ["check", "--show-settings", str(tmp_path / "model.py")])

    assert result.exit_code == 0
    assert 'preset = "minimal"' in result.stdout


def test_invalid_project_table_is_rejected(tmp_path: Path) -> None:
    config = tmp_path / "pyproject.toml"
    config.write_text("tool.ordnung = 1")

    result = CliRunner().invoke(commands, ["check", "--config", str(config)])

    assert result.exit_code == 2
    assert "tool.ordnung" in result.stderr


def test_pytest_order_cannot_reorder_enum_values(tmp_path: Path) -> None:
    config = tmp_path / "ordnung.toml"
    config.write_text('sort = "name"\nclass.builtin = ["pytest", "..."]\n')
    path = tmp_path / "states.py"
    source = "from enum import Enum\n\n\nclass TestStatus(Enum):\n    ZULU = 1\n    ALPHA = 2\n"
    path.write_text(source)

    result = CliRunner().invoke(commands, ["format", str(path)])

    assert result.exit_code == 0
    assert path.read_text() == source
