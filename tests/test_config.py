from __future__ import annotations

import re
import tomllib
from pathlib import Path

import msgspec
import pytest
from click.testing import CliRunner, Result

from ordnung._internal.cli import commands
from ordnung._internal.config.builder import SettingsBuilder
from ordnung._internal.config.schema import SettingsTable
from ordnung._internal.domain.order import Sort
from ordnung._internal.source.names import TargetVersion

FUNCTIONS = "def update():\n    pass\n\n\ndef create():\n    pass\n"
KEYS = Path(__file__).parent.parent / "docs" / "reference" / "keys.md"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project with `pyproject.toml` that sorts by name, a file at its top and one in `sub`; the working directory."""
    monkeypatch.chdir(tmp_path)

    (tmp_path / "pyproject.toml").write_text('[tool.ordnung]\nsort = "name"\n')
    (tmp_path / "top.py").write_text(FUNCTIONS)
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "low.py").write_text(FUNCTIONS)

    return tmp_path


def test_nearest_config_applies(project: Path) -> None:
    sort = _sort_of(project / "sub" / "low.py")

    assert sort is Sort.NAME


def test_config_below_replaces_one_above(project: Path) -> None:
    (project / "sub" / "ordnung.toml").write_text('section-comments = "attach"\n')

    sort = _sort_of(project / "sub" / "low.py")

    assert sort is Sort.SOURCE


def test_ordnung_toml_wins_over_pyproject(project: Path) -> None:
    (project / "ordnung.toml").write_text('sort = "source"\n')

    sort = _sort_of(project / "top.py")

    assert sort is Sort.SOURCE


def test_pyproject_without_table_of_ordnung_is_passed_over(project: Path) -> None:
    (project / "sub" / "pyproject.toml").write_text('[project]\nname = "sub"\n')

    sort = _sort_of(project / "sub" / "low.py")

    assert sort is Sort.NAME


def test_config_given_applies_to_every_file(project: Path) -> None:
    (project / "other.toml").write_text('sort = "source"\n')

    result = _run("check", "--config", "other.toml", "--show-settings", "sub/low.py")

    assert _settings(result).sort is Sort.SOURCE


def test_config_reorders_files(project: Path) -> None:
    result = _run("format", "top.py")

    assert (result.exit_code, (project / "top.py").read_text().lstrip().startswith("def create")) == (0, True)


def test_exclude_starts_from_directory_of_config(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (project / "pyproject.toml").write_text('[tool.ordnung]\nextend-exclude = ["/sub/low.py"]\n')
    (project / "sub" / "kept.py").write_text(FUNCTIONS)
    monkeypatch.chdir(project / "sub")

    result = _run("check", "--show-files")

    assert result.stdout == "kept.py\n"


@pytest.mark.parametrize(
    ("config", "message"),
    [
        pytest.param('sort-by = "name"', "ordnung.toml: Object contains unknown field `sort-by`", id="unknown-key"),
        pytest.param("section-comments = 1", "ordnung.toml: section-comments: Expected `str`, got `int`", id="type"),
        pytest.param('target-version = "py311"', "target-version: Invalid enum value 'py311'", id="enum"),
        pytest.param(
            'module.group-order = ["function", "nope"]',
            "module.group-order: no group `nope`: neither a built-in group of a module nor one of module.groups",
            id="unknown-group",
        ),
        pytest.param(
            'class.group-order = ["constant"]\nmodule.group-order = ["main-block", "field"]',
            "module.group-order: no group `field`",
            id="group-of-other-scope",
        ),
        pytest.param('module.group-order = ["function", "function"]', "`function` is listed twice", id="twice"),
        pytest.param(
            'class.groups.method = { name = ["x"] }', "class.groups.method: the name of a built-in group", id="taken"
        ),
        pytest.param(
            'class.groups."*" = { name = ["x"] }', "class.groups.*: the name of a built-in group", id="rest-taken"
        ),
        pytest.param(
            'class.groups.fixtures = { name = ["f"] }\nclass.groups.tests = { names = ["x"] }',
            "class.groups.tests: Object contains unknown field `names`",
            id="group",
        ),
        pytest.param("sort = ", "ordnung.toml: Invalid value (at line 1, column 8)", id="toml"),
        pytest.param('class.sort = "name"', "class: Object contains unknown field `sort`", id="class-key"),
        pytest.param("class = 1", "class: Expected `object`, got `int`", id="class-type"),
        pytest.param("overrides = 1", "overrides: Expected `array`, got `int`", id="overrides-type"),
        pytest.param(
            'class.overrides = [{ match = { kind = ["method"] }, group-order = ["*"] }]',
            "class.overrides[0].match: no group of a module `method`",
            id="class-order-match",
        ),
        pytest.param(
            'class.overrides = [{ match = { name = ["*"] }, group-order = ["nope"] }]',
            "class.overrides[0].group-order: no group `nope`",
            id="class-order-order",
        ),
        pytest.param(
            'class.overrides = [{ match = { name = ["*"] }, group-order = ["*"], plain = "field" }]',
            "class.overrides[0]: Object contains unknown field `plain`",
            id="class-order-key",
        ),
        pytest.param(
            '[[overrides]]\nfiles = ["tests/**"]\nmodule.group-order = ["nope"]',
            "overrides[0].module.group-order: no group `nope`",
            id="override",
        ),
        pytest.param(
            'class.groups.empty = { sort = "name" }', "class.groups.empty: a group needs a filter", id="no-filter"
        ),
        pytest.param(
            'class.groups.odd = { kind = ["methods"] }', "class.groups.odd: no built-in group `methods`", id="kind"
        ),
        pytest.param(
            'module.groups.odd = { kind = ["method"] }',
            "module.groups.odd: no built-in group `method` of a module to filter by",
            id="kind-of-other-scope",
        ),
        pytest.param(
            'class.groups.tests = { name = ["test_*"] }',
            "class.groups.tests: the group is in no order of a class",
            id="unused-group",
        ),
        pytest.param(
            'class.groups.private = { name = ["x"] }',
            "class.groups.private: the name of a built-in group",
            id="private-taken",
        ),
        pytest.param(
            'class.group-order = [{ group = "method", group-order = ["*", "private"] }]',
            "class.group-order: `private` is not below `method`",
            id="private-nested",
        ),
        pytest.param(
            'class.group-order = ["...", "..."]',
            "class.group-order: `docstring` is listed twice",
            id="preset-order-twice",
        ),
        pytest.param(
            'class.groups.data = { kind = ["field"], sort = "name" }',
            "class.groups.data: fields keep their order",
            id="sorted-fields",
        ),
        pytest.param(
            'class.groups.data = { kind = ["field"], sort = "calls" }',
            "class.groups.data: fields keep their order",
            id="fields-by-calls",
        ),
        pytest.param(
            'class.groups."name:x" = { name = ["x"] }', "class.groups.name:x: the name of a built-in group", id="slot"
        ),
        pytest.param('module.group-order = ["name:"]', "module.group-order: no group `name:`", id="empty-slot"),
        pytest.param(
            'class.group-order = [{ group = "methods", group-order = ["*"] }]',
            "class.group-order: no built-in group `methods` of a class to nest",
            id="nested-unknown",
        ),
        pytest.param(
            'class.group-order = [{ group = "method", group-order = ["sunder-variable"] }]',
            "class.group-order: `sunder-variable` is not below `method`",
            id="nested-not-below",
        ),
        pytest.param(
            'class.group-order = [{ group = "method", group-order = [{ group = "field", group-order = ["*"] }] }]',
            "class.group-order: `field` is not below `method`",
            id="nested-table-not-below",
        ),
        pytest.param(
            'class.groups.tests = { name = ["test_*"] }\nclass.group-order = [{ group = "method", group-order = ["tests", "*"] }]',
            "class.group-order: `tests` is not below `method`",
            id="nested-group-of-user-not-below",
        ),
        pytest.param(
            'class.group-order = ["method", { group = "method", group-order = ["*"] }]',
            "class.group-order: `method` is listed twice",
            id="nested-twice",
        ),
        pytest.param(
            'class.groups.odd = { visibility = ["secret"] }',
            "class.groups.odd.visibility[0]: Invalid enum value",
            id="visibility",
        ),
    ],
)
def test_config_ordnung_cannot_take_stops_run(project: Path, config: str, message: str) -> None:
    (project / "ordnung.toml").write_text(f"{config}\n")

    result = _run("check")

    assert (result.exit_code, message in result.stderr) == (2, True), result.stderr


@pytest.mark.parametrize(
    ("path", "sort"),
    [pytest.param("tests/test_app.py", Sort.NAME, id="matched"), pytest.param("top.py", Sort.SOURCE, id="other")],
)
def test_override_applies_to_files_it_matches(project: Path, path: str, sort: Sort) -> None:
    (project / "pyproject.toml").write_text(
        '[tool.ordnung]\n[[tool.ordnung.overrides]]\nfiles = ["tests/**"]\nsort = "name"\n'
    )

    found = _sort_of(project / path)

    assert found is sort


def test_later_override_wins(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        '[[overrides]]\nfiles = ["*.py"]\nsort = "name"\n[[overrides]]\nfiles = ["top.py"]\nsort = "source"\n',
    )

    sort = _sort_of(project / "top.py")

    assert sort is Sort.SOURCE


@pytest.mark.parametrize(
    ("group_order", "name", "position"),
    [
        pytest.param('["property", "..."]', "property", 0, id="up-to-the-top"),
        pytest.param('["docstring", "property", "..."]', "property", 1, id="up-below-docstring"),
        pytest.param('["...", "dunder-method"]', "dunder-method", -1, id="down-to-the-bottom"),
    ],
)
@pytest.mark.usefixtures("project")
def test_group_listed_takes_its_place_out_of_preset_order(group_order: str, name: str, position: int) -> None:
    Path("ordnung.toml").write_text(f"class.group-order = {group_order}\n")

    result = _run("check", "--show-settings", "top.py")

    order = _settings(result).class_.group_order or ()
    assert (order[position], order.count(name)) == (name, 1)


@pytest.mark.usefixtures("project")
def test_group_listed_in_order_of_some_classes_takes_its_place_out_of_preset_order() -> None:
    Path("ordnung.toml").write_text(
        '[[class.overrides]]\nmatch = { name = ["*"] }\ngroup-order = ["property", "..."]\n'
    )

    result = _run("check", "--show-settings", "top.py")

    order = _settings(result).class_.class_orders[0].group_order
    assert (order[0], order[1], order.count("property")) == ("property", "docstring", 1)


@pytest.mark.usefixtures("project")
def test_groups_of_config_add_to_default_ones() -> None:
    Path("ordnung.toml").write_text(
        'preset = "cce"\nclass.groups.tests = { name = ["test_*"] }\nclass.group-order = ["tests", "..."]\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert set(_settings(result).class_.groups) == {"meta", "outer-fields", "tests"}


@pytest.mark.usefixtures("project")
def test_group_of_preset_name_replaces_that_of_preset() -> None:
    Path("ordnung.toml").write_text('preset = "cce"\nclass.groups.meta = { name = ["Meta*"] }\n')

    result = _run("check", "--show-settings", "top.py")

    assert _settings(result).class_.groups["meta"].name == ("Meta*",)


@pytest.mark.usefixtures("project")
def test_groups_of_override_add_to_those_of_config() -> None:
    Path("ordnung.toml").write_text(
        'class.groups.tests = { name = ["test_*"] }\nclass.group-order = ["tests", "..."]\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.groups.fixtures = { decorator = ["pytest.fixture"] }\n'
        'class.group-order = ["fixtures", "tests", "..."]\n',
    )

    result = _run("check", "--show-settings", "top.py")

    assert set(_settings(result).class_.groups) == {"tests", "fixtures"}


@pytest.mark.parametrize(
    ("requires", "target"),
    [
        pytest.param(">=3.14", TargetVersion.PY314, id="at-least"),
        pytest.param("~=3.13", TargetVersion.PY313, id="compatible"),
        pytest.param(">=3.12,<3.16", TargetVersion.PY312, id="range"),
        pytest.param("<3.16, >= 3.15", TargetVersion.PY315, id="bound-below-second"),
        pytest.param("==3.15.*", TargetVersion.PY315, id="one-version"),
        pytest.param(">3.13", TargetVersion.PY313, id="above"),
        pytest.param(">=3.9", TargetVersion.PY312, id="older-than-any"),
        pytest.param(">=3.20", TargetVersion.PY315, id="newer-than-any"),
        pytest.param("<3.16", TargetVersion.PY312, id="no-bound-below"),
    ],
)
def test_target_version_comes_from_requires_python(project: Path, requires: str, target: TargetVersion) -> None:
    (project / "pyproject.toml").write_text(
        f'[project]\nrequires-python = "{requires}"\n[tool.ordnung]\nsort = "name"\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert _settings(result).target_version is target


def test_target_version_set_wins_over_requires_python(project: Path) -> None:
    (project / "pyproject.toml").write_text(
        '[project]\nrequires-python = ">=3.15"\n[tool.ordnung]\ntarget-version = "py313"\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert _settings(result).target_version is TargetVersion.PY313


def test_target_version_comes_from_pyproject_beside_ordnung_toml(project: Path) -> None:
    (project / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.14"\n')
    (project / "ordnung.toml").write_text('sort = "name"\n')

    result = _run("check", "--show-settings", "top.py")

    assert _settings(result).target_version is TargetVersion.PY314


def test_target_version_comes_from_nearest_pyproject_with_no_config(project: Path) -> None:
    (project / "pyproject.toml").unlink()
    (project / "sub" / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.15"\n')

    result = _run("check", "--show-settings", "sub/low.py")

    assert (result.stdout.splitlines()[0], _settings(result).target_version) == (
        "# the settings of sub/low.py, from the defaults",
        TargetVersion.PY315,
    )


@pytest.mark.parametrize(
    ("pyproject", "message"),
    [
        pytest.param("[project]\nrequires-python = 3.14\n", "project.requires-python: a string is expected", id="type"),
        pytest.param("[project\n", "pyproject.toml: Expected ']'", id="toml"),
    ],
)
def test_requires_python_ordnung_cannot_read_stops_run(project: Path, pyproject: str, message: str) -> None:
    (project / "pyproject.toml").write_text(pyproject)
    (project / "ordnung.toml").write_text('sort = "name"\n')

    result = _run("check")

    assert (result.exit_code, message in result.stderr) == (2, True), result.stderr


@pytest.mark.usefixtures("project")
def test_order_of_some_classes_is_shown_as_written() -> None:
    Path("ordnung.toml").write_text(
        '[[class.overrides]]\nname = "tests"\nmatch = { name = ["Test*"] }\ngroup-order = ["*"]\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert (
        "[[class.overrides]]" in result.stdout,
        [order.name for order in _settings(result).class_.class_orders],
    ) == (
        True,
        ["tests"],
    )


@pytest.mark.usefixtures("project")
def test_override_of_class_order_keeps_orders_of_some_classes() -> None:
    Path("ordnung.toml").write_text(
        '[[class.overrides]]\nname = "tests"\nmatch = { name = ["Test*"] }\ngroup-order = ["*"]\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.group-order = ["method", "*"]\n',
    )

    result = _run("check", "--show-settings", "top.py")

    overrides = [order.name for order in _settings(result).class_.class_orders]

    assert (_settings(result).class_.group_order, overrides) == (("method", "*"), ["tests"])


def test_key_of_pyproject_is_dotted_from_top(project: Path) -> None:
    (project / "pyproject.toml").write_text('[tool.ordnung]\nsort = "random"\n')

    result = _run("format")

    assert "pyproject.toml: tool.ordnung.sort: Invalid enum value 'random'" in result.stderr


def test_pyproject_given_without_table_of_ordnung_stops_run(project: Path) -> None:
    (project / "pyproject.toml").write_text('[project]\nname = "app"\n')

    result = _run("check", "--config", "pyproject.toml")

    assert (result.exit_code, "tool.ordnung: the file has no table [tool.ordnung]" in result.stderr) == (2, True)


@pytest.mark.usefixtures("project")
def test_show_settings_names_source() -> None:
    result = _run("check", "--show-settings", "top.py")

    assert result.stdout.splitlines()[0] == "# the settings of top.py, from pyproject.toml"


@pytest.mark.usefixtures("project")
def test_show_settings_prints_settings_as_toml() -> None:
    result = _run("format", "--show-settings", "top.py")

    assert _settings(result) == SettingsBuilder(SettingsTable(sort=Sort.NAME)).table


def test_defaults_are_those_of_docs() -> None:
    block = re.search(r"#+ The default config\n.*?```toml\n(?P<toml>.*?)```", KEYS.read_text(), re.DOTALL)
    assert block is not None

    documented = msgspec.convert(tomllib.loads(block["toml"])["tool"]["ordnung"], SettingsTable)

    assert SettingsBuilder(documented).table == SettingsBuilder(SettingsTable()).table


def _sort_of(path: Path) -> Sort:
    return _settings(_run("check", "--show-settings", str(path))).sort


def _settings(result: Result) -> SettingsTable:
    return msgspec.convert(tomllib.loads(result.stdout), SettingsTable)


def _run(*arguments: str) -> Result:
    return CliRunner().invoke(commands.commands, arguments)
