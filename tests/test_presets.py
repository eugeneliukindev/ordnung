from __future__ import annotations

import re
import subprocess
import sys
import tomllib
from pathlib import Path

import msgspec
import pytest

from ordnung._internal.config.compiler import compile_settings
from ordnung._internal.config.integrations import BUILTIN_ORDERS
from ordnung._internal.config.loader import read_config_file
from ordnung._internal.config.presets import PRESETS
from ordnung._internal.config.resolver import resolve
from ordnung._internal.config.schema import Config, Preset
from ordnung._internal.domain.groups import CLASS_GROUPS, MODULE_GROUPS
from ordnung._internal.domain.member import BuiltinOrder
from ordnung._internal.domain.planner import GroupedMember
from ordnung._internal.reorder import reorder

EXAMPLES = Path(__file__).parent.parent / "docs" / "examples"
PRESETS_PAGE = Path(__file__).parent.parent / "docs" / "reference" / "presets.md"
PRIVATE = Path(__file__).parent.parent / "docs" / "tutorial" / "order.md"

# every kind of member of a class, out of every order the presets know
SHUFFLED = '''import abc
import functools


class Account(abc.ABC):
    """An account."""

    def _check(self):
        pass

    @staticmethod
    def _normalize(text):
        return text

    def __secret(self):
        pass

    @functools.cached_property
    def _cache(self):
        return {}

    def save(self):
        pass

    def delete(self):
        pass

    @staticmethod
    def parse(text):
        return text

    @abc.abstractmethod
    def charge(self, amount):
        pass

    @property
    def title(self):
        return self.name

    def __repr__(self):
        return self.name

    def __str__(self):
        return self.name

    @classmethod
    def load(cls, path):
        return cls(path)

    @classmethod
    def _missing_(cls, value):
        return None

    def __call__(self):
        pass

    def __init__(self, name):
        self.name = name

    def __new__(cls, *args):
        return super().__new__(cls)

    def __init_subclass__(cls):
        pass

    class Meta:
        table = "accounts"

    owner = None
    LIMIT = 10
'''


def test_cce_preset_follows_class_attributes_order(tmp_path: Path) -> None:
    config = tmp_path / "ordnung.toml"
    config.write_text('preset = "cce"\n')
    module = tmp_path / "account.py"

    module.write_bytes(reorder(SHUFFLED.encode(), read_config_file(config).resolve_for(module).settings).output)

    assert (_found(module), _found(tmp_path / "shuffled.py", SHUFFLED)) == ("", "CCE001")


@pytest.mark.parametrize("preset", [pytest.param(preset, id=preset.value) for preset in Preset])
def test_docs_select_each_preset(preset: Preset) -> None:
    block = re.search(rf"## `{re.escape(preset)}`\n.*?```toml\n(?P<toml>.*?)```", PRESETS_PAGE.read_text(), re.DOTALL)
    assert block is not None

    written = msgspec.convert(tomllib.loads(block["toml"])["tool"]["ordnung"], Config)

    effective = resolve(written)

    assert written.preset == preset
    assert effective.module == PRESETS[preset].module
    assert effective.class_.order == PRESETS[preset].class_.order
    assert effective.class_.builtin == (PRESETS[preset].class_.builtin or ())


def test_every_preset_and_builtin_order_has_its_tables() -> None:
    assert (set(PRESETS), set(BUILTIN_ORDERS)) == (set(Preset), set(BuiltinOrder))


def test_private_member_example_uses_the_default_groups() -> None:
    source = PRIVATE.read_text().split("```python\n", 1)[1].split("```", 1)[0]
    expected = [line.split("  # ")[1] for line in source.splitlines() if "  # " in line]

    result = reorder(source.encode(), compile_settings(resolve(Config())))

    assert result.output == source.encode()
    assert [
        item.member.group for item in result.placements if item.owner and isinstance(item.member, GroupedMember)
    ] == expected


def test_reference_lists_exactly_the_available_groups() -> None:
    page = (EXAMPLES.parent / "reference" / "groups.md").read_text()
    sections = page.split("## The groups of a ")[1:]

    for section, groups in zip(sections, (MODULE_GROUPS, CLASS_GROUPS), strict=True):
        listed: list[str] = []
        for line in section.splitlines():
            if line.startswith("| `"):
                cells = line.split("|")
                listed.extend(re.findall(r"`([^`]+)`", cells[1] + cells[-2]))

        assert sorted(listed) == sorted(group.name for group in groups)


def test_examples_show_each_group_under_its_parent() -> None:
    for scope, groups in (("module", MODULE_GROUPS), ("class", CLASS_GROUPS)):
        page = (EXAMPLES / f"{scope}.md").read_text()
        tree = page.split(f"```text\n{scope}\n", 1)[1].split("```", 1)[0]
        parents: dict[str, str] = {}
        path = [scope]
        for branch in tree.splitlines():
            prefix, name = branch.rsplit(" ", 1)
            depth = (len(prefix) + 1) // 4
            path[depth:] = [name]
            parents[name] = path[depth - 1]

        assert parents == {group.name: group.parent.name if group.parent else scope for group in groups}


@pytest.mark.parametrize(
    "example",
    [
        pytest.param("module", id="module"),
        pytest.param("class", id="class"),
        *(pytest.param(order, id=order.value) for order in BuiltinOrder),
    ],
)
def test_example_labels_every_group(tmp_path: Path, example: str) -> None:
    page = (EXAMPLES / f"{example}.md").read_text()
    source = page.split("```python\n", 1)[1].split("```", 1)[0]
    config = tmp_path / "ordnung.toml"
    config.write_text(page.partition("```toml\n")[2].split("```", 1)[0])
    labels = {
        number: line.split("  # ", 1)[1].split(" - ", 1)[0]
        for number, line in enumerate(source.splitlines(), start=1)
        if "  # " in line
    }

    result = reorder(source.encode(), read_config_file(config).resolve_for(tmp_path / "example.py").settings)

    assert result.output == source.encode()
    shown: list[str] = []
    for placement in result.placements:
        if placement.line in labels and isinstance(placement.member, GroupedMember):
            group = placement.member.group
            assert labels.pop(placement.line) == group, placement.line

            if placement.owner:
                if isinstance(example, BuiltinOrder):
                    assert placement.order_name == example
                shown.append(group)
            elif example == "module":
                shown.append(group)

    assert not labels
    if isinstance(example, BuiltinOrder):
        expected = BUILTIN_ORDERS[example].order or PRESETS[Preset.ORDNUNG].class_.order
        assert expected is not None
        # attrs lists fields separately. Struct supplies its own constructor.
        omitted = {
            BuiltinOrder.ATTRS: {"attribute"},
            BuiltinOrder.MSGSPEC: {"name:__new__", "name:__init__"},
        }
        assert tuple(dict.fromkeys(shown)) == tuple(
            group for group in expected if group not in omitted.get(example, set())
        )
    else:
        groups = MODULE_GROUPS if example == "module" else CLASS_GROUPS
        assert {group.name for group in groups} <= set(shown)


def _found(module: Path, source: str | None = None) -> str:
    """Return CCE001 if flake8-class-attributes-order rejects the class."""
    if source is not None:
        module.write_text(source)

    linted = subprocess.run(  # noqa: S603 - the flake8 of the tests, on a file of the test
        [sys.executable, "-m", "flake8", "--isolated", "--select=CCE001", str(module)],
        capture_output=True,
        text=True,
        check=False,
    )

    return "CCE001" if "CCE001" in linted.stdout else ""
