from __future__ import annotations

import re
import textwrap
import tomllib
from pathlib import Path

import msgspec
import pytest
from click.testing import CliRunner, Result

from ordnung._internal.cli.commands import commands
from ordnung._internal.config.resolver import resolve
from ordnung._internal.config.schema import Config
from ordnung._internal.domain.order import Sort
from ordnung._internal.source.file import TargetVersion
from tests.docs import read_page

FUNCTIONS = "def update():\n    pass\n\n\ndef create():\n    pass\n"
KEYS = Path(__file__).parent.parent / "docs" / "reference" / "configuration.md"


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


@pytest.mark.parametrize(
    ("names", "expected"),
    [
        pytest.param((".ordnung.toml",), Sort.CALLS, id="hidden-before-pyproject"),
        pytest.param((".ordnung.toml", "ordnung.toml"), Sort.SOURCE, id="standalone-before-hidden"),
    ],
)
def test_configuration_priority_in_one_directory(project: Path, names: tuple[str, ...], expected: Sort) -> None:
    for name in names:
        (project / name).write_text('sort = "calls"\n' if name.startswith(".") else 'sort = "source"\n')

    sort = _sort_of(project / "top.py")

    assert sort is expected


def test_nearer_hidden_configuration_takes_precedence(project: Path) -> None:
    (project / "ordnung.toml").write_text('sort = "source"\n')
    (project / "sub" / ".ordnung.toml").write_text('sort = "calls"\n')

    sort = _sort_of(project / "sub" / "low.py")

    assert sort is Sort.CALLS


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
            'module.order = ["function", "nope"]',
            "module.order: no group `nope`: neither a built-in group of a module nor one of module.groups",
            id="unknown-group",
        ),
        pytest.param(
            'class.order = ["constant"]\nmodule.order = ["main-block", "field"]',
            "module.order: no group `field`",
            id="group-of-other-scope",
        ),
        pytest.param('module.order = ["function", "function"]', "`function` is listed twice", id="twice"),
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
            'class.rules = [{ match = { kind = ["method"] }, use = "enum" }]',
            "class.rules[0].match: no group of a module `method`",
            id="class-order-match",
        ),
        pytest.param(
            'class.orders.custom.order = ["nope"]',
            "class.orders.custom.order: no group `nope`",
            id="class-order-order",
        ),
        pytest.param(
            'class.orders.custom.plain = "field"',
            "class.orders.custom: Object contains unknown field `plain`",
            id="class-order-key",
        ),
        pytest.param(
            'class.rules = [{ match = {}, use = "missing" }]',
            "class.rules[0].use: unknown class order",
            id="unknown-order",
        ),
        pytest.param(
            'class.builtin = ["missing"]', "class.builtin: unknown built-in class order", id="unknown-builtin"
        ),
        pytest.param(
            "class.orders.foo.groups.bad = { unknown = true }",
            "class.orders.foo.groups.bad: Object contains unknown",
            id="unknown-local-filter",
        ),
        pytest.param(
            'class.orders.foo.groups.bad = { name = ["x"] }',
            "class.orders.foo.groups.bad: the group is not used",
            id="unused-local",
        ),
        pytest.param(
            'class.orders.foo.groups.method = { name = ["x"] }',
            "class.orders.foo.groups.method: the name of a built-in group",
            id="shadowed-group",
        ),
        pytest.param("class.group-order = []", "replace `group-order` with `order`", id="old-order"),
        pytest.param("class.extend-builtin = []", 'use `builtin = ["...", "pytest"]`', id="old-builtin"),
        pytest.param("class.overrides = []", "define class.orders.<name>", id="old-rules"),
        pytest.param(
            '[[overrides]]\nfiles = ["tests/**"]\nmodule.order = ["nope"]',
            "overrides[0].module.order: no group `nope`",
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
            'class.order = [{ group = "method", order = ["*", "private"] }]',
            "class.order: `private` is not below `method`",
            id="private-nested",
        ),
        pytest.param(
            'class.order = ["...", "..."]',
            "class.order: `docstring` is listed twice",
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
        pytest.param('module.order = ["name:"]', "module.order: no group `name:`", id="empty-slot"),
        pytest.param(
            'class.order = [{ group = "methods", order = ["*"] }]',
            "class.order: no built-in group `methods` of a class to nest",
            id="nested-unknown",
        ),
        pytest.param(
            'class.order = [{ group = "method", order = ["sunder-variable"] }]',
            "class.order: `sunder-variable` is not below `method`",
            id="nested-not-below",
        ),
        pytest.param(
            'class.order = [{ group = "method", order = [{ group = "field", order = ["*"] }] }]',
            "class.order: `field` is not below `method`",
            id="nested-table-not-below",
        ),
        pytest.param(
            'class.groups.tests = { name = ["test_*"] }\nclass.order = [{ group = "method", order = ["tests", "*"] }]',
            "class.order: `tests` is not below `method`",
            id="nested-group-of-user-not-below",
        ),
        pytest.param(
            'class.order = ["method", { group = "method", order = ["*"] }]',
            "class.order: `method` is listed twice",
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
    ("order", "name", "position"),
    [
        pytest.param('["property", "..."]', "property", 0, id="up-to-the-top"),
        pytest.param('["docstring", "property", "..."]', "property", 1, id="up-below-docstring"),
        pytest.param('["...", "dunder-method"]', "dunder-method", -1, id="down-to-the-bottom"),
    ],
)
@pytest.mark.usefixtures("project")
def test_group_listed_takes_its_place_out_of_preset_order(order: str, name: str, position: int) -> None:
    Path("ordnung.toml").write_text(f"class.order = {order}\n")

    result = _run("check", "--show-settings", "top.py")

    expanded = _settings(result).class_.order or ()
    assert (expanded[position], expanded.count(name)) == (name, 1)


@pytest.mark.usefixtures("project")
def test_group_listed_in_order_of_some_classes_takes_its_place_out_of_preset_order() -> None:
    Path("ordnung.toml").write_text(
        'class.orders.custom.order = ["property", "..."]\n[[class.rules]]\nmatch = {}\nuse = "custom"\n'
    )

    result = _run("check", "--show-settings", "top.py")

    order = _settings(result).class_.orders["custom"].order
    assert order is not None
    assert (order[0], order[1], order.count("property")) == ("property", "docstring", 1)


@pytest.mark.usefixtures("project")
def test_groups_of_config_add_to_default_ones() -> None:
    Path("ordnung.toml").write_text(
        'preset = "cce"\nclass.groups.tests = { name = ["test_*"] }\nclass.order = ["tests", "..."]\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert set(_settings(result).class_.groups) == {"meta", "relation-field", "tests"}


@pytest.mark.usefixtures("project")
def test_group_of_preset_name_replaces_that_of_preset() -> None:
    Path("ordnung.toml").write_text('preset = "cce"\nclass.groups.meta = { name = ["Meta*"] }\n')

    result = _run("check", "--show-settings", "top.py")

    assert _settings(result).class_.groups["meta"].name == ("Meta*",)


@pytest.mark.usefixtures("project")
def test_groups_of_override_add_to_those_of_config() -> None:
    Path("ordnung.toml").write_text(
        'class.builtin = []\nclass.groups.tests = { name = ["test_*"] }\nclass.order = ["tests", "..."]\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.groups.fixtures = { decorator = ["pytest.fixture"] }\n'
        'class.order = ["fixtures", "tests", "..."]\n',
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


@pytest.mark.parametrize(
    "filename", [pytest.param("ordnung.toml", id="standalone"), pytest.param(".ordnung.toml", id="hidden")]
)
def test_target_version_comes_from_pyproject_beside_ordnung_toml(project: Path, filename: str) -> None:
    (project / "pyproject.toml").write_text('[project]\nrequires-python = ">=3.14"\n')
    (project / filename).write_text('sort = "name"\n')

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


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        pytest.param(
            "",
            ("enum", "unittest", "pydantic", "django", "drf", "attrs", "dataclass", "msgspec", "sqlmodel"),
            id="default",
        ),
        pytest.param('preset = "pep8"', (), id="pep8"),
        pytest.param('preset = "cce"', (), id="cce"),
        pytest.param("class.builtin = []", (), id="disabled"),
        pytest.param('class.builtin = ["pytest"]', ("pytest",), id="replace"),
        pytest.param(
            'class.builtin = ["...", "sqlalchemy", "enum", "pytest", "sqlalchemy"]',
            (
                "enum",
                "unittest",
                "pydantic",
                "django",
                "drf",
                "attrs",
                "dataclass",
                "msgspec",
                "sqlmodel",
                "sqlalchemy",
                "pytest",
            ),
            id="extend-once-in-order",
        ),
    ],
)
def test_builtin_selection(project: Path, config: str, expected: tuple[str, ...]) -> None:
    (project / "ordnung.toml").write_text(config)

    settings = _settings(_run("check", "--show-settings", "top.py"))

    assert settings.class_.builtin == expected


def test_overrides_extend_and_clear_builtin_orders(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        'class.builtin = ["...", "sqlalchemy"]\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.builtin = ["...", "pytest"]\n'
        '[[overrides]]\nfiles = ["sub/**"]\nclass.builtin = []\n'
    )

    top = _settings(_run("check", "--show-settings", "top.py"))
    low = _settings(_run("check", "--show-settings", "sub/low.py"))

    assert top.class_.builtin == (
        "enum",
        "unittest",
        "pydantic",
        "django",
        "drf",
        "attrs",
        "dataclass",
        "msgspec",
        "sqlmodel",
        "sqlalchemy",
        "pytest",
    )
    assert low.class_.builtin == ()
    assert low.class_.groups == {}


@pytest.mark.usefixtures("project")
def test_order_of_some_classes_is_shown_as_written() -> None:
    Path("ordnung.toml").write_text(
        'class.orders.tests.order = ["*"]\n[[class.rules]]\nmatch = { name = ["Test*"] }\nuse = "tests"\n'
    )

    result = _run("check", "--show-settings", "top.py")

    assert (
        "[[class.rules]]" in result.stdout,
        [rule.use for rule in _settings(result).class_.rules or ()],
    ) == (
        True,
        ["tests"],
    )


@pytest.mark.usefixtures("project")
def test_override_of_class_order_keeps_orders_of_some_classes() -> None:
    Path("ordnung.toml").write_text(
        'class.orders.tests.order = ["*"]\n[[class.rules]]\nmatch = { name = ["Test*"] }\nuse = "tests"\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.order = ["method", "*"]\n',
    )

    result = _run("check", "--show-settings", "top.py")

    overrides = [rule.use for rule in _settings(result).class_.rules or ()]

    assert (_settings(result).class_.order, overrides) == (("method", "*"), ["tests"])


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

    assert _settings(result) == resolve(Config(sort=Sort.NAME))


def test_defaults_are_those_of_docs() -> None:
    block = re.search(r"#+ The default config\n.*?```toml\n(?P<toml>.*?)```", read_page(KEYS), re.DOTALL)
    assert block is not None

    documented = msgspec.convert(tomllib.loads(block["toml"])["tool"]["ordnung"], Config)

    assert documented == Config()


def test_configuration_tabs_describe_the_same_settings() -> None:
    tabs = re.compile(
        r'=== "pyproject\.toml"\n\n    ```toml\n(.*?)    ```\n\n'
        r'=== "ordnung\.toml / \.ordnung\.toml"\n\n    ```toml\n(.*?)    ```',
        re.DOTALL,
    )

    for path in KEYS.parent.parent.rglob("*.md"):
        page = read_page(path)
        pairs = tabs.findall(page)

        assert len(pairs) == page.count('=== "pyproject.toml"'), path
        for project, standalone in pairs:
            assert tomllib.loads(project)["tool"]["ordnung"] == tomllib.loads(standalone), path


def test_all_documented_configs_load(tmp_path: Path) -> None:
    docs = KEYS.parent.parent
    pages = [*sorted(docs.rglob("*.md")), docs.parent / "README.md"]

    for page in pages:
        document_text = read_page(page)
        for block in re.findall(r"^[ \t]*```toml\n(.*?)^[ \t]*```", document_text, re.MULTILINE | re.DOTALL):
            config = textwrap.dedent(block)
            document = tomllib.loads(config)
            if "language-server" in document:
                continue

            name = "pyproject.toml" if "tool" in document else "ordnung.toml"
            path = tmp_path / name
            path.write_text(config)

            result = _run("check", "--config", str(path), "--show-settings", str(tmp_path / "example.py"))

            assert result.exit_code == 0, (page, result.stderr, result.exception)
            assert resolve(_settings(result)) == _settings(result), page


def test_named_order_overrides_inherit_local_groups(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        "[class.orders.service]\n"
        'order = ["field", "operations", "*"]\n'
        'groups.operations = { name = ["run"] }\n'
        '[[class.rules]]\nmatch = { name = ["*Service"] }\nuse = "service"\n'
        '[[overrides]]\nfiles = ["sub/**"]\nclass.orders.service.order = ["operations", "..."]\n'
    )

    top = _settings(_run("check", "--show-settings", "top.py"))
    low = _settings(_run("check", "--show-settings", "sub/low.py"))

    assert top.class_.orders["service"].order == ("field", "operations", "*")
    assert low.class_.orders["service"].order == ("operations", "field", "*")
    assert low.class_.orders["service"].groups["operations"].name == ("run",)


def test_replacing_a_named_order_drops_unused_inherited_groups(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        "[class.orders.service]\n"
        'order = ["field", "operations", "*"]\n'
        'groups.operations = { name = ["run"] }\n'
        '[[overrides]]\nfiles = ["sub/**"]\nclass.orders.service.order = ["*"]\n'
    )

    result = _run("check", "--show-settings", "sub/low.py")

    assert result.exit_code == 0
    assert _settings(result).class_.orders["service"].groups == {}
    assert resolve(_settings(result)) == _settings(result)


def test_rules_reuse_disabled_orders_and_keep_groups_local(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        "class.builtin = []\n"
        '[[class.rules]]\nmatch = { name = ["Input"] }\nuse = "pydantic"\n'
        '[[class.rules]]\nmatch = {}\nuse = "drf"\n'
        '[[overrides]]\nfiles = ["sub/**"]\nclass.rules = []\n'
    )
    source = (
        "import pydantic\n\n"
        "class Input:\n"
        "    def validate_order(self): ...\n"
        "    @pydantic.field_validator('name')\n"
        "    def clean(self): ...\n\n"
        "class Output:\n"
        "    def validate_order(self): ...\n"
    )
    (project / "top.py").write_text(source)
    (project / "sub/low.py").write_text(source)

    top = _run("groups", "top.py")
    low = _run("groups", "sub/low.py")

    assert "class Input (order pydantic)" in top.stdout
    assert "class Output (order drf)" in top.stdout
    assert re.findall(r"validator\s+(\w+)", top.stdout) == ["clean", "validate_order"]
    assert "(order " not in low.stdout


def test_sqlalchemy_customization_distinguishes_plain_attributes(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        'class.builtin = ["sqlalchemy"]\nclass.orders.sqlalchemy.order = ["relationship", "..."]\n'
    )
    (project / "top.py").write_text(
        "from sqlalchemy.orm import registry, mapped_column, relationship\n\n"
        "mapper = registry()\n\n"
        "@mapper.mapped\n"
        "class Account:\n"
        "    user_id = mapped_column()\n"
        "    user = relationship()\n"
        "    label = 'account'\n"
    )

    result = _run("groups", "top.py")

    assert "class Account (order sqlalchemy)" in result.stdout
    assert re.search(r"column\s+user_id", result.stdout)
    assert re.search(r"relationship\s+user", result.stdout)
    assert re.search(r"attribute\s+label", result.stdout)


@pytest.mark.parametrize(
    ("order", "group"),
    [
        pytest.param("", "attribute", id="default"),
        pytest.param('class.order = ["...", "field"]', "field", id="separate-fields"),
    ],
)
def test_attrs_fields_keep_order_with_automatic_matches_disabled(project: Path, order: str, group: str) -> None:
    (project / "ordnung.toml").write_text(f'sort = "name"\nclass.builtin = []\n{order}\n')
    source = "import attr\n\n\n@attr.s\nclass Person:\n    surname = attr.ib()\n    name = attr.ib()\n"
    (project / "top.py").write_text(source)

    result = _run("groups", "top.py")
    formatted = _run("format", "top.py")

    assert "(order attrs)" not in result.stdout
    assert re.findall(rf"\d+\s+{group}\s+(\w+)", result.stdout) == ["surname", "name"]
    assert formatted.exit_code == 0
    assert (project / "top.py").read_text() == source


def test_nested_exclusions_apply_from_every_starting_directory(project: Path) -> None:
    (project / "sub/ordnung.toml").write_text('extend-exclude = ["low.py"]\n')
    (project / "sub/kept.py").write_text(FUNCTIONS)

    root = _run("check", "--show-files", ".")
    nested = _run("check", "--show-files", "sub")
    explicit = _run("check", "--show-files", "sub/low.py")
    forced = _run("check", "--force-exclude", "--show-files", "sub/low.py")
    pinned = _run("check", "--config", "pyproject.toml", "--show-files", ".")

    assert root.stdout == "top.py\nsub/kept.py\n"
    assert nested.stdout == "sub/kept.py\n"
    assert explicit.stdout == "sub/low.py\n"
    assert forced.stdout == ""
    assert "sub/low.py" in pinned.stdout


def test_later_override_can_restore_a_local_group(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        "[class.orders.service]\n"
        'order = ["field", "operations", "*"]\n'
        'groups.operations = {name = ["run"]}\n'
        '[[class.rules]]\nmatch = {}\nuse = "service"\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.orders.service.order = ["*"]\n'
        '[[overrides]]\nfiles = ["top*"]\nclass.orders.service.order = ["operations", "..."]\n'
    )
    (project / "top.py").write_text("class Service:\n    def run(self): ...\n")

    result = _run("groups", "top.py")
    shown = _run("check", "--show-settings", "top.py")

    assert result.exit_code == shown.exit_code == 0
    assert re.search(r"operations\s+run", result.stdout)
    assert _settings(shown).class_.orders["service"].order == ("operations", "*")


def test_only_matching_overrides_supply_module_groups(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        '[[overrides]]\nfiles = ["top*"]\nmodule.groups.operations = {name = ["run"]}\n'
        '[[overrides]]\nfiles = ["*.py"]\nmodule.order = ["operations", "..."]\n'
    )
    (project / "top.py").write_text("def run(): ...\n")

    matched = _run("groups", "top.py")
    invalid = _run("check", "sub/low.py")

    assert matched.exit_code == 0
    assert re.search(r"operations\s+run", matched.stdout)
    assert invalid.exit_code == 2
    assert "operations" in invalid.stderr


def test_only_matching_overrides_supply_named_orders(project: Path) -> None:
    (project / "ordnung.toml").write_text(
        '[[overrides]]\nfiles = ["top*"]\nclass.orders.service.order = ["*"]\n'
        '[[overrides]]\nfiles = ["*.py"]\nclass.rules = [{match = {}, use = "service"}]\n'
    )

    top = _run("check", "--show-settings", "top.py")
    invalid = _run("check", "--show-settings", "sub/low.py")
    checked = _run("check", "sub/low.py")

    assert top.exit_code == 0
    assert "service" in _settings(top).class_.orders
    assert invalid.exit_code == checked.exit_code == 2
    assert "unknown class order" in invalid.stderr
    assert invalid.stderr == checked.stderr


def _sort_of(path: Path) -> Sort:
    return _settings(_run("check", "--show-settings", str(path))).sort


def _settings(result: Result) -> Config:
    return msgspec.convert(tomllib.loads(result.stdout), Config)


def _run(*arguments: str) -> Result:
    return CliRunner().invoke(commands, arguments)
