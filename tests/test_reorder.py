from __future__ import annotations

import pickle
import warnings
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from ordnung._internal.config.compiler import compile_settings
from ordnung._internal.config.loader import read_config_file
from ordnung._internal.config.resolver import resolve
from ordnung._internal.config.schema import Config
from ordnung._internal.domain.order import GroupedMember, Sort
from ordnung._internal.domain.plan import Move
from ordnung._internal.ir.body import BodyKind
from ordnung._internal.reorder import reorder
from ordnung._internal.source.file import SourceError

if TYPE_CHECKING:
    from ordnung._internal.reorder import Settings

CASES = [pytest.param(path, id=path.name) for path in sorted((Path(__file__).parent / "cases").iterdir())]


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(path.parent, id=path.parent.name)
        for path in sorted((Path(__file__).parent / "cases").glob("docs-*/ordnung.toml"))
    ],
)
def test_documented_configuration_is_what_changes_the_example(case: Path) -> None:
    source = (case / "input.py").read_bytes()
    defaults = compile_settings(resolve(Config()))

    original = reorder(source, defaults)
    configured = reorder(source, _settings(case))

    assert original.output == source
    assert configured.output != source


@pytest.mark.parametrize("case", CASES)
def test_case_comes_out_as_expected(case: Path) -> None:
    source = (case / "input.py").read_bytes()

    result = reorder(source, _settings(case))

    assert result.output == (case / "expected.py").read_bytes()


@pytest.mark.parametrize("case", CASES)
def test_second_run_changes_nothing(case: Path) -> None:
    source = (case / "expected.py").read_bytes()

    result = reorder(source, _settings(case))

    assert (result.output, result.moves) == (source, ())


@pytest.mark.parametrize("case", CASES)
def test_moves_tell_whether_case_changes(case: Path) -> None:
    source = (case / "input.py").read_bytes()

    result = reorder(source, _settings(case))

    assert bool(result.moves) == (result.output != source)


def test_call_order_keeps_classes_in_their_own_group() -> None:
    source = b"def helper():\n    return 0\n\n\ndef build():\n    return Item(helper())\n\n\nclass Item: ...\n"
    settings = compile_settings(resolve(Config(sort=Sort.CALLS)))

    result = reorder(source, settings)

    assert (
        result.output
        == b"class Item: ...\n\n\ndef build():\n    return Item(helper())\n\n\ndef helper():\n    return 0\n"
    )


def test_quoted_classvar_with_postponed_annotations_keeps_constructor_order() -> None:
    source = (
        b"from __future__ import annotations\n\n"
        b"from dataclasses import dataclass\nfrom typing import ClassVar\n\n\n"
        b"@dataclass\nclass Item:\n    name: str\n"
        b'    tag: "ClassVar[str]" = "x"\n'
    )

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.output == source


def test_moved_constants_keep_the_gap_after_a_barrier() -> None:
    source = b"initialize()\n\n\nlimit = 1\nMIN = 2\nMAX = 3\n"

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.output == b"initialize()\n\n\nMIN = 2\nMAX = 3\n\nlimit = 1\n"


def test_move_is_the_fewest_members_that_explain_order() -> None:
    source = b"LIMIT = 1\n\nclass User:\n    name: str\n\n    def save(self):\n        pass\n\n    LIMIT = 2\n"

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.moves == (
        Move(body_kind=BodyKind.CLASS, member=GroupedMember("LIMIT", "constant"), line=9, column=4, after=None),
    )


def test_escape_in_code_warns_nothing() -> None:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reorder(b'def load():\n    pass\n\n\nPATTERN = "\\d"\n', compile_settings(resolve(Config())))

    assert caught == []


def test_source_libcst_cannot_read_is_error() -> None:
    source = b"x = 1\ndef broken(:\n"

    with pytest.raises(SourceError) as error:
        reorder(source, compile_settings(resolve(Config())))

    assert error.value.line == 2


def test_source_error_comes_back_from_another_process() -> None:
    error = SourceError(line=2, column=11, reason="tokenizer error")

    copied = pickle.loads(pickle.dumps(error))  # noqa: S301 - the bytes were made here

    assert (str(copied), copied.reason) == ("2:11: tokenizer error", "tokenizer error")


def test_empty_file_stays_empty() -> None:
    source = b""

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.output == source


def test_expression_nested_deeper_than_python_recurses_is_read() -> None:
    # as a generated polynomial: `a + a + ...` nests one level for each term
    source = b"def run():\n    pass\n\n\nTOTAL = " + b" + ".join([b"a"] * 3000) + b"\n"

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.output.startswith(b"TOTAL = a + a")


@pytest.mark.parametrize("terms", [30_000, 100_000])
def test_expression_nested_deeper_than_ordnung_reads_is_a_source_error(terms: int) -> None:
    source = b"TOTAL = " + b" + ".join([b"a"] * terms) + b"\n"

    with pytest.raises(SourceError, match="nests too deep"):
        reorder(source, compile_settings(resolve(Config())))


@pytest.mark.parametrize("ending", [pytest.param(b"\n", id="lf"), pytest.param(b"\r\n", id="crlf")])
def test_multiline_decorator_moves_with_its_opening_line(ending: bytes) -> None:
    settings = compile_settings(resolve(Config(sort=Sort.NAME)))
    decorated = b"@(\n    # decorator\n    staticmethod\n)\n@classmethod\ndef a(): ...".replace(b"\n", ending)
    earlier = b"def z(): ..."
    gap = ending * 3

    result = reorder(earlier + gap + decorated, settings)

    assert result.output == decorated + gap + earlier
    assert reorder(result.output, settings).output == result.output


def test_skip_file_inside_a_string_is_text() -> None:
    source = b'message = """\n# ordnung: skip-file\n"""\n\n\ndef z(): ...\n\n\ndef a(): ...\n'
    settings = compile_settings(resolve(Config(sort=Sort.NAME)))

    result = reorder(source, settings)

    assert result.output.endswith(b"def a(): ...\n\n\ndef z(): ...\n")


def test_skip_file_on_broken_code() -> None:
    source = b"# ordnung: skip-file\ndef broken(:\n"

    result = reorder(source, compile_settings(resolve(Config())))

    assert result.output == source


def _settings(case: Path) -> Settings:
    config = case / "ordnung.toml"
    return (
        read_config_file(config).resolve_for(case / "input.py").settings
        if config.exists()
        else compile_settings(resolve(Config()))
    )
