"""Compare observable Python behavior before and after ordering trusted test snippets."""

from __future__ import annotations

import runpy
from itertools import permutations
from typing import TYPE_CHECKING

import pytest

from ordnung._internal.config.loader import read_config_file
from ordnung._internal.config.resolver import ConfigResolver
from ordnung._internal.config.schema import Config
from ordnung._internal.domain.order import GroupedMember, Sort
from ordnung._internal.reorder import reorder

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    ("header", "declarations", "observation"),
    [
        pytest.param(
            "from enum import Enum, member as register\n\n\nclass Record(Enum):",
            (
                "ZULU = 1",
                "@register\ndef action(): ...",
                "@register\nclass Nested: ...",
                "ALPHA = 2",
            ),
            "tuple(Record.__members__)",
            id="enum",
        ),
        pytest.param(
            "from enum import Enum\nfrom typing import ClassVar\n\n\nclass Record(Enum):",
            ("Z: ClassVar[int] = 1", "class Inner: ...", "A = 2", "def label(self): ..."),
            "tuple(Record.__members__)",
            marks=pytest.mark.filterwarnings("ignore:In 3.13 classes created inside an enum:DeprecationWarning"),
            id="enum-classvar-and-nested-class",
        ),
        pytest.param(
            "from dataclasses import dataclass, KW_ONLY, fields\nfrom inspect import signature\n\n\n@dataclass\nclass Record:",
            ("zulu: int", "_: KW_ONLY", "alpha: str", "def label(self): ..."),
            "str(signature(Record)), tuple(item.name for item in fields(Record))",
            id="dataclass",
        ),
    ],
)
@pytest.mark.parametrize(
    "config",
    [
        pytest.param("", id="default"),
        pytest.param('preset = "minimal"', id="minimal"),
        pytest.param('preset = "cce"', id="cce"),
        pytest.param('sort = "name"\nclass.builtin = []\nclass.order = ["method", "field", "*"]', id="custom"),
    ],
)
def test_declaration_order(
    tmp_path: Path, header: str, declarations: tuple[str, ...], observation: str, config: str
) -> None:
    settings_file = tmp_path / "ordnung.toml"
    settings_file.write_text(config)
    path = tmp_path / "example.py"
    settings = read_config_file(settings_file).resolve_for(path).settings

    for order in permutations(declarations):
        body = "\n".join(order).replace("\n", "\n    ")
        source = f"{header}\n    {body}\n\n\nresult = {observation}\n".encode()
        path.write_bytes(source)
        before = runpy.run_path(str(path))["result"]

        output = reorder(source, settings).output
        path.write_bytes(output)

        assert runpy.run_path(str(path))["result"] == before, source
        assert reorder(output, settings).output == output, source


def test_noqa_checks_the_resulting_order() -> None:
    settings = ConfigResolver(Config(sort=Sort.NAME)).resolve_for("sample.py").settings
    comment = "  # noqa: ORD001"

    for names in permutations("abcd"):
        for index in range(len(names)):
            source = "".join(
                f"def {name}(): ...{comment if position == index else ''}\n" for position, name in enumerate(names)
            )

            result = reorder(source.encode(), settings)
            without = reorder(source.replace(comment, "").encode(), settings)

            same_order = result.output.replace(comment.encode(), b"") == without.output
            assert bool(result.comment_issues) == same_order, source


@pytest.mark.parametrize(
    ("source", "unused"),
    [
        pytest.param(
            b"def z(): ...\n@staticmethod  # noqa: ORD001\ndef a(): ...  # noqa: ORD001\n", [2, 3], id="twice"
        ),
        pytest.param(b"def z(): ...\n# section\n\ndef a(): ...  # noqa: ORD001\n", [4], id="section"),
        pytest.param(b"def z(): ...\n@overload  # noqa: ORD001\ndef a(): ...\ndef a(): ...\n", [], id="overload"),
        pytest.param(
            b"class T:\n    def z(self): ...\n    @property  # noqa: ORD002\n    def a(self): ...\n    @a.setter\n    def a(self, value): ...\n",
            [],
            id="setter",
        ),
        pytest.param(b"class T:\n    class Inner:\n        Z = 1  # noqa: ORD002\n        A = 2\n", [], id="nested"),
        pytest.param(b"print(0)  # noqa: ORD001\n", [1], id="fixed"),
        pytest.param(b"# noqa: ORD001\nx = 0\n", [1], id="standalone"),
    ],
)
def test_noqa_respects_other_barriers(source: bytes, unused: list[int]) -> None:
    settings = ConfigResolver(Config(sort=Sort.NAME)).resolve_for("sample.py").settings

    result = reorder(source, settings)

    assert [issue.line for issue in result.comment_issues] == unused


@pytest.mark.parametrize(
    "header",
    [
        pytest.param("from dataclasses import dataclass as model\n@model\nclass TestRecord:", id="dataclass"),
        pytest.param("from attrs import define as model\n@model\nclass TestRecord:", id="attrs"),
        pytest.param("from msgspec import Struct as Model\nclass TestRecord(Model):", id="msgspec"),
        pytest.param("from pydantic import BaseModel as Model\nclass TestRecord(Model):", id="pydantic"),
        pytest.param("from sqlmodel import SQLModel as Model\nclass TestRecord(Model):", id="sqlmodel"),
    ],
)
@pytest.mark.parametrize(
    ("selection", "expected_order"),
    [
        pytest.param("class.builtin = []", None, id="default-layout"),
        pytest.param('class.builtin = ["pytest", "..."]', "pytest", id="auto-layout"),
        pytest.param('class.rules = [{match = {name = ["Test*"]}, use = "pytest"}]', "pytest", id="explicit-layout"),
    ],
)
def test_fields_survive_layout_selection(
    tmp_path: Path, header: str, selection: str, expected_order: str | None
) -> None:
    config = tmp_path / "ordnung.toml"
    layout = '["class-variable", "field", "*"]'
    config.write_text(f'sort = "name"\nclass.order = {layout}\nclass.orders.pytest.order = {layout}\n{selection}\n')
    settings = read_config_file(config).resolve_for(tmp_path / "example.py").settings

    for declarations in permutations(("zulu: int", "alpha: str", "shared: CV[int] = 1")):
        body = "\n    ".join(declarations)
        source = f"from typing import ClassVar as CV\n{header}\n    {body}\n".encode()

        result = reorder(source, settings)
        members = [pos for pos in result.placements if pos.owner is not None]

        assert {pos.order_name for pos in members} == {expected_order}
        assert {pos.member.name: pos.member.group for pos in members if isinstance(pos.member, GroupedMember)} == {
            "alpha": "field",
            "zulu": "field",
            "shared": "class-variable",
        }
        assert [line.strip() for line in result.output.decode().splitlines() if line.startswith("    ")] == list(
            declarations
        )
        assert reorder(result.output, settings).output == result.output
