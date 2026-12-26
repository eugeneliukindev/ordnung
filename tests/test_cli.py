from __future__ import annotations

import json
import runpy
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from click.testing import CliRunner, Result

from ordnung import __version__
from ordnung._internal.cli.commands import commands, main
from ordnung._internal.reorder import reorder
from tests.docs import read_page

if TYPE_CHECKING:
    from ordnung._internal.reorder import ReorderResult, Settings

OUT_OF_ORDER = "def run():\n    pass\n\n\nLIMIT = 1\n"
IN_ORDER = "LIMIT = 1\n\n\ndef run():\n    pass\n"


HELD = '''"""Doc."""


def make_settings():
    return {}


SETTINGS = make_settings()
print("loaded")
LIMIT = 1


class User:
    def save(self):
        pass

    # --- fields ---

    name: str
'''


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project with a file out of order and one in order, the working directory."""
    monkeypatch.chdir(tmp_path)

    (tmp_path / "app.py").write_text(OUT_OF_ORDER)
    (tmp_path / "clean.py").write_text(IN_ORDER)

    return tmp_path


@pytest.mark.usefixtures("project")
def test_check_reports_member_out_of_order() -> None:
    result = _run("check")

    assert (result.exit_code, result.stdout) == (
        1,
        (
            "app.py:5:1: ORD001 constant `LIMIT` must come first\n"
            "     5 | LIMIT = 1\n"
            "\n"
            "Found 1 error.\n"
            "[*] 1 fixable with `ordnung check --fix`.\n"
        ),
    )


@pytest.mark.usefixtures("project")
def test_check_passes_files_in_order() -> None:
    result = _run("check", "clean.py")

    assert (result.exit_code, result.stdout) == (0, "All checks passed!\n")


def test_check_fix_reorders_file(project: Path) -> None:
    result = _run("check", "--fix")

    assert (result.exit_code, (project / "app.py").read_text()) == (0, IN_ORDER)


@pytest.mark.usefixtures("project")
def test_check_fix_exits_non_zero_when_asked() -> None:
    result = _run("check", "--fix", "--exit-non-zero-on-fix")

    assert result.exit_code == 1


def test_check_diff_changes_nothing(project: Path) -> None:
    result = _run("check", "--diff")

    assert (result.exit_code, (project / "app.py").read_text()) == (1, OUT_OF_ORDER)
    assert "--- app.py\n+++ app.py\n" in result.stdout


def test_format_reorders_files_and_counts_them(project: Path) -> None:
    result = _run("format")

    assert (result.exit_code, result.stdout) == (0, "1 file reformatted, 1 file left unchanged\n")
    assert (project / "app.py").read_text() == IN_ORDER


def test_format_check_changes_nothing(project: Path) -> None:
    result = _run("format", "--check")

    assert (result.exit_code, result.stdout) == (
        1,
        "Would reformat: app.py\n1 file would be reformatted, 1 file already formatted\n",
    )
    assert (project / "app.py").read_text() == OUT_OF_ORDER


def test_diff_of_crlf_file_ends_lines_alike(project: Path) -> None:
    (project / "app.py").write_bytes(OUT_OF_ORDER.replace("\n", "\r\n").encode())

    result = _run("format", "--diff")

    assert "\r" not in result.stdout


def test_format_diff_changes_nothing(project: Path) -> None:
    result = _run("format", "--diff")

    assert (result.exit_code, (project / "app.py").read_text()) == (1, OUT_OF_ORDER)
    assert result.stdout.endswith("-\n-\n-LIMIT = 1\n")


@pytest.mark.parametrize(
    ("output_format", "expected"),
    [
        pytest.param(
            "concise",
            (
                "app.py:5:1: ORD001 constant `LIMIT` must come first\nFound 1 error.\n"
                "[*] 1 fixable with `ordnung check --fix`.\n"
            ),
            id="concise",
        ),
        pytest.param(
            "github",
            "::error title=ordnung (ORD001),file=app.py,line=5,col=1::constant `LIMIT` must come first\n",
            id="github",
        ),
    ],
)
@pytest.mark.usefixtures("project")
def test_check_prints_format_asked_for(output_format: str, expected: str) -> None:
    result = _run("check", "--output-format", output_format)

    assert result.stdout == expected


@pytest.mark.usefixtures("project")
def test_check_prints_json() -> None:
    result = _run("check", "--output-format", "json")

    assert json.loads(result.stdout) == [
        {"code": "ORD001", "message": "constant `LIMIT` must come first", "filename": "app.py", "line": 5, "column": 1},
    ]


@pytest.mark.usefixtures("project")
def test_check_counts_violations_by_code() -> None:
    result = _run("check", "--statistics")

    assert result.stdout == "    1\tORD001\ta member of a module out of order\n"


def test_file_that_is_no_python_fails_run_but_not_others(project: Path) -> None:
    (project / "broken.py").write_text("def broken(:\n")

    result = _run("check")

    assert result.exit_code == 2
    assert "broken.py:1:12: error: invalid syntax" in result.stderr
    assert "ORD001" in result.stdout


@pytest.mark.parametrize(
    ("config", "files"),
    [
        pytest.param("", "app.py\nclean.py\npkg/kept.py\n", id="gitignore-respected"),
        pytest.param(
            "respect-gitignore = false\n",
            "app.py\nclean.py\ngenerated/model.py\npkg/kept.py\npkg/local.py\n",
            id="gitignore-off",
        ),
    ],
)
def test_show_files_leaves_out_what_gitignore_ignores(project: Path, config: str, files: str) -> None:
    (project / "ordnung.toml").write_text(config)
    (project / ".gitignore").write_text("generated/\n")
    (project / "generated").mkdir()
    (project / "generated" / "model.py").write_text(IN_ORDER)
    (project / "pkg").mkdir()
    (project / "pkg" / ".gitignore").write_text("local.py\n")
    (project / "pkg" / "local.py").write_text(IN_ORDER)
    (project / "pkg" / "kept.py").write_text(IN_ORDER)
    (project / ".nox").mkdir()
    (project / ".nox" / "env.py").write_text(IN_ORDER)

    result = _run("check", "--show-files")

    assert result.stdout == files


@pytest.mark.parametrize(
    ("arguments", "files"),
    [
        pytest.param((), "app.py\nclean.py\nsrc/lib.py\n", id="default-exclude"),
        pytest.param(("--exclude", "src"), "app.py\nclean.py\n.venv/ignored.py\n", id="exclude-in-place"),
        pytest.param(("--extend-exclude", "clean.py"), "app.py\nsrc/lib.py\n", id="extend-exclude"),
        pytest.param((".venv/ignored.py",), ".venv/ignored.py\n", id="named-file-read"),
        pytest.param(("--force-exclude", ".venv/ignored.py"), "", id="force-exclude"),
    ],
)
def test_show_files_lists_files_read(project: Path, arguments: tuple[str, ...], files: str) -> None:
    (project / ".venv").mkdir()
    (project / ".venv" / "ignored.py").write_text(OUT_OF_ORDER)
    (project / "src").mkdir()
    (project / "src" / "lib.py").write_text(IN_ORDER)

    result = _run("check", "--show-files", *arguments)

    assert result.stdout == files


def test_message_names_member_to_follow(project: Path) -> None:
    (project / "app.py").write_text("import os\n\n\ndef run():\n    pass\n\n\nLIMIT = 1\n")

    result = _run("check", "app.py", "--output-format", "concise")

    assert result.stdout.splitlines()[0] == "app.py:8:1: ORD001 constant `LIMIT` must come after import `os`"


@pytest.mark.usefixtures("project")
def test_format_lists_files_it_would_read() -> None:
    result = _run("format", "--show-files")

    assert result.stdout == "app.py\nclean.py\n"


def test_message_names_block_with_no_name_by_its_group(project: Path) -> None:
    source = "from typing import TYPE_CHECKING\n\n\ndef run():\n    pass\n\n\nif TYPE_CHECKING:\n    import os\n"
    (project / "app.py").write_text(source)

    result = _run("check", "app.py", "--output-format", "concise")

    assert result.stdout.splitlines()[0] == "app.py:8:1: ORD001 the type-checking block must come after import `typing`"


@pytest.mark.usefixtures("project")
def test_check_reads_stdin() -> None:
    result = _run("check", "--stdin-filename", "piped.py", stdin=OUT_OF_ORDER)

    assert (result.exit_code, result.stdout.splitlines()[0]) == (
        1,
        "piped.py:5:1: ORD001 constant `LIMIT` must come first",
    )


@pytest.mark.parametrize(
    "arguments",
    [pytest.param(("check", "--fix"), id="check-fix"), pytest.param(("format",), id="format")],
)
@pytest.mark.usefixtures("project")
def test_fix_of_stdin_writes_code_to_stdout(arguments: tuple[str, ...]) -> None:
    result = _run(*arguments, "--stdin-filename", "piped.py", stdin=OUT_OF_ORDER)

    assert (result.exit_code, result.stdout) == (0, IN_ORDER)


@pytest.mark.parametrize(
    "arguments",
    [pytest.param(("check", "clean.py"), id="check"), pytest.param(("format", "clean.py"), id="format")],
)
@pytest.mark.usefixtures("project")
def test_quiet_prints_nothing_when_all_is_in_order(arguments: tuple[str, ...]) -> None:
    result = _run(*arguments, "--quiet")

    assert (result.exit_code, result.stdout) == (0, "")


@pytest.mark.usefixtures("project")
def test_verbose_names_each_file_read() -> None:
    result = _run("format", "--check", "--verbose")

    assert result.stderr == "Reading app.py\nReading clean.py\n"


@pytest.mark.parametrize(
    "arguments",
    [
        pytest.param(("check", "--fix"), id="check-fix"),
        pytest.param(("format",), id="format"),
    ],
)
def test_moved_constants_share_one_block(project: Path, arguments: tuple[str, ...]) -> None:
    module = project / "app.py"
    source = b"MIN = 1\n\n\ndef run(): ...\n\n\nMAX = 5\n"
    module.write_bytes(source)

    report = _run("check", "app.py")
    unchanged = module.read_bytes()
    fixed = _run(*arguments, "app.py")

    assert (report.exit_code, unchanged) == (1, source)
    assert fixed.exit_code == 0
    assert module.read_bytes() == b"MIN = 1\nMAX = 5\n\n\ndef run(): ...\n"


def test_check_fix_and_format_write_same_files(project: Path) -> None:
    _run("check", "--fix")
    fixed = (project / "app.py").read_text()
    (project / "app.py").write_text(OUT_OF_ORDER)

    _run("format")

    assert (project / "app.py").read_text() == fixed


@pytest.mark.usefixtures("project")
def test_missing_path_is_refused() -> None:
    result = _run("check", "missing.py")

    assert (result.exit_code, "'missing.py' does not exist" in result.stderr) == (2, True)


def test_check_reports_comment_of_ordnung_with_unknown_word(project: Path) -> None:
    (project / "clean.py").write_text("# ordnung: of\n" + IN_ORDER)

    result = _run("check", "clean.py")

    assert (result.exit_code, result.stdout.splitlines()[0], "fixable" in result.stdout) == (
        1,
        "clean.py:1:1: ORD003 `# ordnung: of` does nothing: ordnung knows `off`, `on` and `skip-file`",
        False,
    )


def test_check_tells_skip_is_gone(project: Path) -> None:
    (project / "legacy.py").write_text("class Legacy:  # ordnung: skip\n    pass\n")

    result = _run("check", "--output-format", "concise", "legacy.py")

    assert result.stdout.splitlines()[0] == (
        "legacy.py:1:16: ORD003 `# ordnung: skip` is gone: put `# ordnung: off` as the first line of the class"
    )


def test_check_reports_noqa_that_keeps_nothing(project: Path) -> None:
    (project / "clean.py").write_text(IN_ORDER.replace("LIMIT = 1", "LIMIT = 1  # noqa: ORD001"))

    result = _run("check", "--output-format", "concise", "clean.py")

    assert (result.exit_code, result.stdout.splitlines()[0]) == (
        1,
        "clean.py:1:12: ORD004 `# noqa: ORD001` keeps nothing in place",
    )


def test_check_takes_noqa_that_keeps_member(project: Path) -> None:
    (project / "app.py").write_text(OUT_OF_ORDER.replace("LIMIT = 1", "LIMIT = 1  # noqa: ORD001"))

    result = _run("check", "app.py")

    assert (result.exit_code, result.stdout) == (0, "All checks passed!\n")


def test_check_leaves_noqa_of_no_code_alone(project: Path) -> None:
    (project / "clean.py").write_text(IN_ORDER.replace("LIMIT = 1", "LIMIT = 1  # noqa"))

    result = _run("check", "clean.py")

    assert (result.exit_code, result.stdout) == (0, "All checks passed!\n")


def test_check_fix_fails_on_mistake_of_comment(project: Path) -> None:
    (project / "app.py").write_text("# ordnung: of\n" + OUT_OF_ORDER)

    result = _run("check", "--fix", "app.py")

    assert (result.exit_code, (project / "app.py").read_text().endswith("def run():\n    pass\n")) == (1, True)


def test_check_statistics_count_mistakes_of_comments(project: Path) -> None:
    (project / "app.py").write_text("# ordnung: of\n" + OUT_OF_ORDER)

    result = _run("check", "--statistics", "app.py")

    assert result.stdout == (
        "    1\tORD001\ta member of a module out of order\n"
        "    1\tORD003\ta comment of ordnung with a word it does not know\n"
    )


def test_rule_explains_code() -> None:
    result = _run("rule", "ord002")

    assert result.stdout.startswith("ORD002: a member of a class out of order\n\n")


def test_rule_refuses_unknown_code() -> None:
    result = _run("rule", "X001")

    assert (result.exit_code, "no rule X001; the rules are ORD001, ORD002" in result.stderr) == (2, True)


def test_rule_explains_code_of_comment() -> None:
    result = _run("rule", "ORD004")

    assert result.stdout.startswith("ORD004: a noqa of ordnung that keeps nothing in place\n\n")


def test_version_names_installed_version() -> None:
    result = _run("version")

    assert result.stdout.startswith("ordnung 0.")


@pytest.mark.parametrize(
    ("source", "code"),
    [
        pytest.param("# ordnung: blah\nLIMIT = 1\n", "ORD003", id="unknown-pragma"),
        pytest.param("LIMIT = 1  # noqa: ORD001\n", "ORD004", id="unused-noqa"),
    ],
)
def test_cache_preserves_comment_diagnostics(project: Path, source: str, code: str) -> None:
    (project / "clean.py").write_text(source)

    first = _run("check", "clean.py")
    second = _run("check", "clean.py")
    uncached = _run("check", "--no-cache", "clean.py")

    assert first.exit_code == second.exit_code == uncached.exit_code == 1
    assert code in first.stdout
    assert first.stdout == second.stdout == uncached.stdout


def test_overlapping_paths_are_checked_once(project: Path) -> None:
    path = project / "app.py"

    result = _run("check", "app.py", ".", str(path), "--output-format", "concise")

    assert result.exit_code == 1
    assert result.stdout.count("ORD001") == 1


@pytest.mark.parametrize("newline", [pytest.param("\n", id="lf"), pytest.param("\r\n", id="crlf")])
def test_late_batch_failure_preserves_earlier_files(
    project: Path, monkeypatch: pytest.MonkeyPatch, newline: str
) -> None:
    first = project / "app.py"
    second = project / "clean.py"
    first.write_text(OUT_OF_ORDER, newline=newline)
    second.write_text(IN_ORDER, newline=newline)
    original = first.read_bytes()
    failing_source = second.read_bytes()

    def fail_second(source: bytes, settings: Settings) -> ReorderResult:
        if source == failing_source:
            message = "last batch"
            raise RuntimeError(message)
        return reorder(source, settings)

    monkeypatch.setattr("ordnung._internal.run._BATCH_SIZE", 1)
    monkeypatch.setattr("ordnung._internal.run.reorder", fail_second)

    result = _run("format", "app.py", "clean.py")

    assert isinstance(result.exception, RuntimeError)
    assert str(result.exception) == "last batch"
    assert first.read_bytes() == original


def test_clean_file_is_not_parsed_again(project: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _run("check")
    read: list[bytes] = []

    def counted(source: bytes, settings: Settings) -> ReorderResult:
        read.append(source)
        return reorder(source, settings)

    monkeypatch.setattr("ordnung._internal.run.reorder", counted)

    result = _run("check")

    assert (result.exit_code, read) == (1, [(project / "app.py").read_bytes()])


def test_no_cache_writes_no_cache(project: Path) -> None:
    _run("check", "--no-cache")

    assert not (project / ".ordnung_cache").exists()


def test_broken_cache_is_written_again(project: Path) -> None:
    _run("check")
    entries = next((project / ".ordnung_cache").rglob("in-order.json"))
    entries.write_text("not json")

    _run("check")

    assert (list(json.loads(entries.read_text())), (project / ".ordnung_cache" / ".gitignore").exists()) == (
        ["clean.py"],
        True,
    )


def test_cache_forgets_removed_file(project: Path) -> None:
    _run("check")
    (project / "clean.py").rename(project / "renamed.py")

    _run("check")

    entries = next((project / ".ordnung_cache").rglob("in-order.json"))
    assert list(json.loads(entries.read_text())) == ["renamed.py"]


def test_cache_of_other_version_is_removed(project: Path) -> None:
    (project / ".ordnung_cache" / "0.0.1").mkdir(parents=True)

    _run("check")

    cache = project / ".ordnung_cache"
    assert (
        sorted(path.name for path in cache.iterdir()),
        (cache / "CACHEDIR.TAG").read_text().startswith("Signature: 8a477f597d28d172789f06886806bc55"),
    ) == (
        sorted([".gitignore", "CACHEDIR.TAG", __version__]),
        True,
    )


def test_bug_is_reported_with_exit_code_2(
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def broken(*_: object) -> object:
        raise RuntimeError

    monkeypatch.setattr("ordnung._internal.run.reorder", broken)
    monkeypatch.setattr(sys, "argv", ["ordnung", "check", str(project / "app.py")])

    with pytest.raises(SystemExit) as stopped:
        main()

    assert (stopped.value.code, "this is a bug of ordnung" in capsys.readouterr().err) == (2, True)


def test_module_runs_command_line(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "argv", ["ordnung", "version"])

    with pytest.raises(SystemExit) as stopped:
        runpy.run_module("ordnung", run_name="__main__")

    assert (stopped.value.code, capsys.readouterr().out.startswith("ordnung 0.")) == (0, True)


def test_groups_show_group_of_each_member_and_what_holds_it(project: Path) -> None:
    (project / "held.py").write_text(HELD)

    result = _run("groups", "held.py")

    assert result.stdout == (
        "held.py\n"
        "  module\n"
        '     1  docstring  """Doc."""\n'
        "     4  function   make_settings\n"
        "     8  constant   SETTINGS         kept after function `make_settings` at line 4: it is needed at import\n"
        '     9  barrier    print("loaded")\n'
        "    10  constant   LIMIT            kept after the barrier at line 9\n"
        "    13  class      User             kept after the barrier at line 9\n"
        "  class User\n"
        "    14  method     save\n"
        "    19  attribute  name             kept below the section comment above line 19\n"
    )


def test_groups_tell_group_of_user_named_barrier_from_barrier(project: Path) -> None:
    (project / "held.py").write_text(HELD)
    (project / "barrier.toml").write_text(
        '[module]\norder = ["docstring", "constant", "barrier", "*"]\n\n'
        '[module.groups]\nbarrier = { name = ["make_*"] }\n'
    )

    result = _run("groups", "held.py", "--config", "barrier.toml")

    assert "kept after barrier `make_settings` at line 4: it is needed at import" in result.stdout


@pytest.mark.parametrize(
    "example",
    [
        pytest.param(path.parent, id=path.parent.name)
        for path in sorted((Path(__file__).parent / "cases").glob("docs-*/input.py"))
    ],
)
def test_documented_diff(project: Path, example: Path) -> None:
    before = (example / "input.py").read_text()
    expected_diff = (example / "change.diff").read_text().splitlines()
    filename = expected_diff[0].removeprefix("--- ")
    source = project / filename
    source.parent.mkdir(exist_ok=True)
    source.write_text(before)
    config = example / "ordnung.toml"
    if config.exists():
        (project / "ordnung.toml").write_text(config.read_text())

    preview = _run("format", "--diff", "--quiet", filename)
    unchanged = source.read_text()
    applied = _run("format", filename)
    checked = _run("check", filename)

    assert preview.exit_code == 1
    assert [line.rstrip() for line in preview.stdout.splitlines()] == expected_diff
    assert unchanged == before
    assert applied.exit_code == checked.exit_code == 0
    assert source.read_text() == (example / "expected.py").read_text()


@pytest.mark.parametrize(
    ("page", "filename"),
    [
        pytest.param("tutorial/first-steps.md", "orders.py", id="first-steps"),
        pytest.param("reference/cli.md", "models.py", id="class-variables"),
        pytest.param("advanced/orders.md", "states.py", id="overlapping-orders"),
    ],
)
def test_documented_groups_report(project: Path, page: str, filename: str) -> None:
    document = read_page(Path(__file__).resolve().parents[1] / "docs" / page)
    example, report = document.split("```text\n", 1)
    if '--8<-- "docs-first/input.py"' in example:
        source = (Path(__file__).parent / "cases" / "docs-first" / "input.py").read_text()
    else:
        source = example.rsplit("```python\n", 1)[1].split("```", 1)[0]
    (project / filename).write_text(source)
    if "```toml\n" in example:
        config = example.rsplit("```toml\n", 1)[1].split("```", 1)[0]
        (project / "ordnung.toml").write_text(config)

    result = _run("groups", filename)

    assert result.exit_code == 0, result.stderr
    assert result.stdout == report.split("```", 1)[0]


def test_groups_name_order_of_class(project: Path) -> None:
    (project / "orders.toml").write_text(
        'class.orders.models.order = ["*"]\n[[class.rules]]\nmatch = { base = ["*Model"] }\nuse = "models"\n'
    )
    (project / "model.py").write_text("class User(Model):\n    name: str\n")

    result = _run("groups", "model.py", "--config", "orders.toml")

    assert result.stdout.splitlines()[3] == "  class User (order models)"


def test_groups_name_member_a_dependency_is_needed_through(project: Path) -> None:
    (project / "chain.py").write_text(
        "class Author:\n    pass\n\n\nclass Query:\n    def get(self):\n        return Author\n\n\nMANAGER = make(Query)\n"
    )

    result = _run("groups", "chain.py")

    assert "kept after class `Author` at line 1: it is needed at import, through class `Query`" in result.stdout


def test_groups_show_each_file_named(project: Path) -> None:
    (project / "a.py").write_text("A = 1\n")
    (project / "b.py").write_text("B = 1\n")

    result = _run("groups", "a.py", "b.py")

    assert result.stdout == "a.py\n  module\n     1  constant  A\n\nb.py\n  module\n     1  constant  B\n"


def test_groups_of_file_that_is_no_python_fails(project: Path) -> None:
    (project / "broken.py").write_text("def broken(:\n")

    result = _run("groups", "broken.py")

    assert (result.exit_code, "broken.py:1:12: error: invalid syntax" in result.stderr) == (2, True)


def _run(*arguments: str, stdin: str | None = None) -> Result:
    return CliRunner().invoke(commands, arguments, input=stdin)
