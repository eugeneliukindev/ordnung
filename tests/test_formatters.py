from __future__ import annotations

import sys
import types
from typing import TYPE_CHECKING

import pytest
from click.testing import CliRunner, Result

from ordnung._internal.adapters.formatters import Formatter, FormatterError, FormatterName, find_formatter
from ordnung._internal.cli.commands import commands

if TYPE_CHECKING:
    from pathlib import Path

OUT_OF_ORDER = "def run( x ):\n  return x\nLIMIT=1\n"
FORMATTED = "LIMIT = 1\n\n\ndef run(x):\n    return x\n"
IN_ORDER = "LIMIT=1\ndef run( x ):\n  return x\n"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A file out of order and one in order, both unformatted; the working directory."""
    monkeypatch.chdir(tmp_path)

    (tmp_path / "app.py").write_text(OUT_OF_ORDER)
    (tmp_path / "clean.py").write_text(IN_ORDER)

    return tmp_path


@pytest.mark.parametrize("formatter", [pytest.param("ruff", id="ruff"), pytest.param("black", id="black")])
@pytest.mark.parametrize(
    "arguments",
    [pytest.param(("format",), id="format"), pytest.param(("check", "--fix"), id="check-fix")],
)
def test_file_reordered_goes_through_formatter(project: Path, formatter: str, arguments: tuple[str, ...]) -> None:
    result = _run(*arguments, "--formatter", formatter)

    assert (result.exit_code, (project / "app.py").read_text()) == (0, FORMATTED)


def test_formatter_of_config_applies(project: Path) -> None:
    (project / "ordnung.toml").write_text('formatter = "ruff"\n')

    _run("format")

    assert (project / "app.py").read_text() == FORMATTED


def test_file_in_order_is_not_formatted(project: Path) -> None:
    _run("format", "--formatter", "ruff")

    assert (project / "clean.py").read_text() == IN_ORDER


def test_diff_shows_code_formatted(project: Path) -> None:
    result = _run("format", "--formatter", "black", "--diff")

    assert (result.exit_code, "+def run(x):\n" in result.stdout, (project / "app.py").read_text()) == (
        1,
        True,
        OUT_OF_ORDER,
    )


@pytest.mark.usefixtures("project")
def test_code_from_stdin_comes_out_formatted() -> None:
    result = _run("format", "--stdin-filename", "piped.py", "--formatter", "ruff", stdin=OUT_OF_ORDER)

    assert result.stdout == FORMATTED


def test_file_excluded_by_formatter_comes_back_reordered_alone(project: Path) -> None:
    (project / "pyproject.toml").write_text('[tool.ruff]\nextend-exclude = ["app.py"]\n')

    _run("format", "--formatter", "ruff")

    assert (project / "app.py").read_text() == "LIMIT=1\ndef run( x ):\n  return x\n"


def test_formatter_that_fails_leaves_file_as_it_was(project: Path) -> None:
    (project / "pyproject.toml").write_text('[tool.ruff]\nline-length = "long"\n')

    result = _run("format", "--formatter", "ruff")

    assert (result.exit_code, "app.py: error: ruff failed:" in result.stderr) == (2, True)
    assert (project / "app.py").read_text() == OUT_OF_ORDER


@pytest.mark.usefixtures("project")
@pytest.mark.parametrize("formatter", [pytest.param("ruff", id="ruff"), pytest.param("black", id="black")])
def test_formatter_installed_nowhere_stops_run(monkeypatch: pytest.MonkeyPatch, formatter: str) -> None:
    monkeypatch.setattr("importlib.util.find_spec", _nowhere)
    monkeypatch.setattr("shutil.which", _nowhere)

    result = _run("format", "--formatter", formatter)

    assert (result.exit_code, f"no {formatter} was found: install ordnung[{formatter}]" in result.stderr) == (2, True)


@pytest.mark.parametrize(
    ("name", "binary"),
    [
        pytest.param(FormatterName.RUFF, "/opt/ruff", id="ruff"),
        pytest.param(FormatterName.BLACK, "/opt/black", id="black"),
    ],
)
def test_formatter_on_path_is_found(monkeypatch: pytest.MonkeyPatch, name: FormatterName, binary: str) -> None:
    monkeypatch.setattr("importlib.util.find_spec", _nowhere)
    monkeypatch.setattr("shutil.which", _in_opt)

    found = find_formatter(name)

    assert found is not None
    assert found.command[0] == binary


def test_ruff_older_than_its_finder_is_found_on_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shutil.which", _in_opt)
    monkeypatch.setattr("importlib.import_module", _ruff_without_finder)

    found = find_formatter(FormatterName.RUFF)

    assert found is not None
    assert found.command[0] == "/opt/ruff"


def test_formatter_that_gives_nothing_back_fails(tmp_path: Path) -> None:
    silent = Formatter(FormatterName.RUFF, (sys.executable, "-c", "import sys"))

    with pytest.raises(FormatterError) as failed:
        silent.format(b"x = 1\n", tmp_path / "app.py")

    assert failed.value.reason == "it gave nothing back"


def _nowhere(_: str) -> None:
    return None


def _in_opt(name: str) -> str:
    return f"/opt/{name}"


def _ruff_without_finder(name: str) -> types.ModuleType:
    return types.ModuleType(name)


def _run(*arguments: str, stdin: str | None = None) -> Result:
    return CliRunner().invoke(commands, arguments, input=stdin)
