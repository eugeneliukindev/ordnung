from __future__ import annotations

import pickle
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from ordnung._internal.config.builder import SettingsBuilder
from ordnung._internal.config.files import read_config_file
from ordnung._internal.config.schema import SettingsTable
from ordnung._internal.core.reorder import reorder
from ordnung._internal.domain.body import BodyKind
from ordnung._internal.domain.planner import Move
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from ordnung._internal.core.settings import Settings

CASES = [pytest.param(path, id=path.name) for path in sorted((Path(__file__).parent / "cases").iterdir())]


@pytest.mark.parametrize("case", CASES)
def test_case_comes_out_as_expected(case: Path) -> None:
    source = (case / "input.py").read_bytes()

    result = reorder(source, _settings(case))

    assert result.source.decode() == (case / "expected.py").read_text()


@pytest.mark.parametrize("case", CASES)
def test_second_run_changes_nothing(case: Path) -> None:
    source = (case / "expected.py").read_bytes()

    result = reorder(source, _settings(case))

    assert (result.source, result.moves) == (source, ())


@pytest.mark.parametrize("case", CASES)
def test_moves_tell_whether_case_changes(case: Path) -> None:
    source = (case / "input.py").read_bytes()

    result = reorder(source, _settings(case))

    assert bool(result.moves) == (result.source != source)


def test_move_is_the_fewest_members_that_explain_order() -> None:
    source = b"LIMIT = 1\n\nclass User:\n    name: str\n\n    def save(self):\n        pass\n\n    LIMIT = 2\n"

    result = reorder(source, SettingsBuilder(SettingsTable()).settings())

    assert result.moves == (
        Move(body_kind=BodyKind.CLASS, name="LIMIT", group="constant", line=9, column=4, after=None, after_group=None),
    )


def test_source_libcst_cannot_read_is_error() -> None:
    source = b"x = 1\ndef broken(:\n"

    with pytest.raises(SourceError) as error:
        reorder(source, SettingsBuilder(SettingsTable()).settings())

    assert error.value.line == 2


def test_source_error_comes_back_from_another_process() -> None:
    error = SourceError(line=2, column=11, reason="tokenizer error")

    copied = pickle.loads(pickle.dumps(error))  # noqa: S301 - the bytes were made here

    assert (str(copied), copied.reason) == ("2:11: tokenizer error", "tokenizer error")


def test_empty_file_stays_empty() -> None:
    source = b""

    result = reorder(source, SettingsBuilder(SettingsTable()).settings())

    assert result.source == source


def _settings(case: Path) -> Settings:
    config = case / "ordnung.toml"
    return (read_config_file(config).builder if config.exists() else SettingsBuilder(SettingsTable())).settings()
