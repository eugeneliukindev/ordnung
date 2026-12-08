from __future__ import annotations

import re
import subprocess
import sys
import textwrap
import tomllib
from pathlib import Path

import msgspec
import pytest

from ordnung._internal.config.loader import read_config_file
from ordnung._internal.config.presets import BUILTIN_ORDERS, PRESETS
from ordnung._internal.config.schema import BuiltinOrder, ClassOrderTable, GroupTable, Preset, SettingsTable
from ordnung._internal.reorder import reorder

PRESETS_PAGE = Path(__file__).parent.parent / "docs" / "presets.md"
SOME_CLASSES = Path(__file__).parent.parent / "docs" / "guide" / "some-classes.md"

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


@pytest.mark.parametrize(
    ("preset", "code"),
    [
        pytest.param(Preset.ORDNUNG, "WPS338", id="ordnung-wemake"),
        pytest.param(Preset.CCE, "CCE001", id="cce"),
    ],
)
def test_preset_puts_class_in_order_its_linter_takes(tmp_path: Path, preset: Preset, code: str) -> None:
    config = tmp_path / "ordnung.toml"
    config.write_text(f'preset = "{preset}"\n')
    module = tmp_path / "account.py"

    module.write_bytes(reorder(SHUFFLED.encode(), read_config_file(config).settings.build()).source)

    assert (_found(module, code), _found(tmp_path / "shuffled.py", code, SHUFFLED)) == ("", code)


@pytest.mark.parametrize("preset", [pytest.param(preset, id=preset.value) for preset in Preset])
def test_docs_write_each_preset_out(preset: Preset) -> None:
    block = re.search(rf"## `{re.escape(preset)}`\n.*?```toml\n(?P<toml>.*?)```", PRESETS_PAGE.read_text(), re.DOTALL)
    assert block is not None

    written = msgspec.convert(tomllib.loads(block["toml"])["tool"]["ordnung"], SettingsTable)

    assert (written.module, written.class_) == (PRESETS[preset].module, PRESETS[preset].class_)


@pytest.mark.parametrize("order", [pytest.param(order, id=order.value) for order in BuiltinOrder])
def test_docs_write_each_builtin_order_out(order: BuiltinOrder) -> None:
    pattern = rf'\?\?\? example "`{re.escape(order)}`"\n\n(?P<block>    ```toml\n.*?    ```)'
    block = re.search(pattern, SOME_CLASSES.read_text(), re.DOTALL)
    assert block is not None

    written = tomllib.loads(textwrap.dedent(block["block"]).removeprefix("```toml\n").removesuffix("```"))["tool"][
        "ordnung"
    ]
    groups = msgspec.convert(written["class"].get("groups", {}), dict[str, GroupTable])
    override = msgspec.convert(written["class"]["overrides"][0], ClassOrderTable)

    shipped = BUILTIN_ORDERS[order]
    assert (groups, msgspec.structs.replace(override, name=None)) == (shipped.groups, shipped.order)


def test_every_preset_and_builtin_order_has_its_tables() -> None:
    assert (set(PRESETS), set(BUILTIN_ORDERS)) == (set(Preset), set(BuiltinOrder))


def _found(module: Path, code: str, source: str | None = None) -> str:
    """The codes the linter finds in the file, of those asked for."""
    if source is not None:
        module.write_text(source)

    linted = subprocess.run(  # noqa: S603 - the flake8 of the tests, on a file of the test
        [sys.executable, "-m", "flake8", "--isolated", f"--select={code}", str(module)],
        capture_output=True,
        text=True,
        check=False,
    )

    return code if code in linted.stdout else ""
