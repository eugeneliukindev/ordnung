from __future__ import annotations

import sys
from collections.abc import AsyncIterator  # noqa: TC003 - pytest-lsp reads the annotations of the fixture
from typing import TYPE_CHECKING

import pytest_lsp
from click.testing import CliRunner
from lsprotocol import types
from pytest_lsp import ClientServerConfig, LanguageClient

from ordnung._internal.cli.commands import commands

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

OUT_OF_ORDER = "def run():\n    pass\n\n\nLIMIT = 1\n"
IN_ORDER = "LIMIT = 1\n\n\ndef run():\n    pass\n"


@pytest_lsp.fixture(  # type: ignore[untyped-decorator]  # pytest-lsp has no types for it
    config=ClientServerConfig(server_command=[sys.executable, "-m", "ordnung", "server"]),
)
async def client(lsp_client: LanguageClient) -> AsyncIterator[LanguageClient]:
    await lsp_client.initialize_session(types.InitializeParams(capabilities=types.ClientCapabilities()))
    yield lsp_client
    await lsp_client.shutdown_session()


async def test_server_reports_member_out_of_order(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)

    diagnostics = client.diagnostics[uri]

    assert [(found.code, found.range.start.line, found.message) for found in diagnostics] == [
        ("ORD001", 4, "constant `LIMIT` must come first"),
    ]


async def test_server_reports_mistake_of_comment(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", IN_ORDER.replace("LIMIT = 1", "LIMIT = 1  # noqa: ORD001"))

    diagnostics = client.diagnostics[uri]

    assert [(found.code, found.range.start.character) for found in diagnostics] == [("ORD004", 11)]


async def test_server_reports_nothing_in_order(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", IN_ORDER)

    diagnostics = list(client.diagnostics[uri])

    assert diagnostics == []


async def test_server_reports_again_on_change(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)
    change = types.TextDocumentContentChangeWholeDocument(text=IN_ORDER)

    client.text_document_did_change(
        types.DidChangeTextDocumentParams(
            text_document=types.VersionedTextDocumentIdentifier(uri=uri, version=2),
            content_changes=[change],
        ),
    )
    await client.wait_for_notification(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)

    assert list(client.diagnostics[uri]) == []


async def test_server_forgets_closed_document(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)

    client.text_document_did_close(
        types.DidCloseTextDocumentParams(text_document=types.TextDocumentIdentifier(uri=uri)),
    )
    await client.wait_for_notification(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)

    assert list(client.diagnostics[uri]) == []


async def test_server_formats_document_into_order(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)

    edits = await client.text_document_formatting_async(_formatting(uri))

    assert [edit.new_text for edit in edits or []] == [IN_ORDER]


async def test_server_formats_nothing_in_order(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", IN_ORDER)

    edits = await client.text_document_formatting_async(_formatting(uri))

    assert list(edits or []) == []


async def test_server_offers_to_order_members(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)

    actions = await client.text_document_code_action_async(_code_action(uri, list(client.diagnostics[uri])))

    assert [(action.title, action.kind) for action in actions or [] if isinstance(action, types.CodeAction)] == [
        ("Order the members", types.CodeActionKind.QuickFix),
        ("Order the members", "source.fixAll.ordnung"),
    ]


async def test_server_offers_nothing_in_order(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "app.py", IN_ORDER)

    actions = await client.text_document_code_action_async(_code_action(uri, []))

    assert list(actions or []) == []


async def test_server_leaves_excluded_file_alone(client: LanguageClient, tmp_path: Path) -> None:
    (tmp_path / "ordnung.toml").write_text('extend-exclude = ["generated.py"]\n')

    uri = await _open(client, tmp_path / "generated.py", OUT_OF_ORDER)

    assert list(client.diagnostics[uri]) == []


async def test_server_leaves_source_it_cannot_read_alone(client: LanguageClient, tmp_path: Path) -> None:
    uri = await _open(client, tmp_path / "broken.py", "def (:\n")

    diagnostics = list(client.diagnostics[uri])

    assert diagnostics == []


async def test_server_tells_mistake_of_config(client: LanguageClient, tmp_path: Path) -> None:
    (tmp_path / "ordnung.toml").write_text('preset = "nope"\n')

    uri = await _open(client, tmp_path / "app.py", OUT_OF_ORDER)

    assert (list(client.diagnostics[uri]), [message.type for message in client.messages]) == (
        [],
        [types.MessageType.Error],
    )


def test_server_without_pygls_tells_to_install_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "pygls", None)
    monkeypatch.delitem(sys.modules, "ordnung._internal.cli.server", raising=False)

    result = CliRunner().invoke(commands, ["server"])

    assert (result.exit_code, "install ordnung[lsp]" in result.stderr) == (2, True)


def test_server_that_cannot_import_itself_is_a_bug(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "ordnung._internal.cli.server", None)

    result = CliRunner().invoke(commands, ["server"])

    assert isinstance(result.exception, ModuleNotFoundError)


async def _open(client: LanguageClient, path: Path, text: str) -> str:
    """Open a file in the editor with some text; the uri of the document, once the server checked it."""
    uri = path.as_uri()
    client.text_document_did_open(
        types.DidOpenTextDocumentParams(
            text_document=types.TextDocumentItem(uri=uri, language_id="python", version=1, text=text),
        ),
    )
    await client.wait_for_notification(types.TEXT_DOCUMENT_PUBLISH_DIAGNOSTICS)
    return uri


def _formatting(uri: str) -> types.DocumentFormattingParams:
    return types.DocumentFormattingParams(
        text_document=types.TextDocumentIdentifier(uri=uri),
        options=types.FormattingOptions(tab_size=4, insert_spaces=True),
    )


def _code_action(uri: str, diagnostics: list[types.Diagnostic]) -> types.CodeActionParams:
    whole = types.Range(start=types.Position(line=0, character=0), end=types.Position(line=0, character=0))
    return types.CodeActionParams(
        text_document=types.TextDocumentIdentifier(uri=uri),
        range=whole,
        context=types.CodeActionContext(diagnostics=diagnostics),
    )
