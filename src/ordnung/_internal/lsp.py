"""Expose diagnostics and whole-document edits to language server clients."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from lsprotocol import types
from pygls.lsp.server import LanguageServer

from ordnung import __version__
from ordnung._internal.config.loader import ConfigError
from ordnung._internal.diagnostics import Violation, find_violations
from ordnung._internal.run import FileResult, analyze_document

if TYPE_CHECKING:
    from pygls.workspace import TextDocument

_FIX_ALL = "source.fixAll.ordnung"

_SERVER = LanguageServer("ordnung", __version__, text_document_sync_kind=types.TextDocumentSyncKind.Full)


def serve() -> None:
    """Talk to an editor over stdin and stdout until it shuts the server down."""
    _SERVER.start_io()


@_SERVER.feature(types.TEXT_DOCUMENT_DID_OPEN)
@_SERVER.feature(types.TEXT_DOCUMENT_DID_CHANGE)
@_SERVER.feature(types.TEXT_DOCUMENT_DID_SAVE)
def _check(
    changed: types.DidOpenTextDocumentParams | types.DidChangeTextDocumentParams | types.DidSaveTextDocumentParams,
) -> None:
    document = _SERVER.workspace.get_text_document(changed.text_document.uri)
    file_result = _file_result(document)
    violations = (
        [] if file_result is None else find_violations(document.uri, file_result.original, file_result.reordered)
    )
    lines = document.source.splitlines() if violations else []
    diagnostics = [_diagnostic(violation, lines[violation.line - 1]) for violation in violations]
    _SERVER.text_document_publish_diagnostics(types.PublishDiagnosticsParams(uri=document.uri, diagnostics=diagnostics))


@_SERVER.feature(types.TEXT_DOCUMENT_DID_CLOSE)
def _forget(closed: types.DidCloseTextDocumentParams) -> None:
    uri = closed.text_document.uri
    _SERVER.text_document_publish_diagnostics(types.PublishDiagnosticsParams(uri=uri, diagnostics=[]))


@_SERVER.feature(types.TEXT_DOCUMENT_FORMATTING)
def _format(request: types.DocumentFormattingParams) -> list[types.TextEdit]:
    return _edits(_SERVER.workspace.get_text_document(request.text_document.uri))


@_SERVER.feature(
    types.TEXT_DOCUMENT_CODE_ACTION,
    types.CodeActionOptions(code_action_kinds=[types.CodeActionKind.QuickFix, _FIX_ALL]),
)
def _actions(request: types.CodeActionParams) -> list[types.CodeAction]:
    document = _SERVER.workspace.get_text_document(request.text_document.uri)
    edits = _edits(document)
    if not edits:
        return []

    edit = types.WorkspaceEdit(changes={document.uri: edits})
    ours = [diagnostic for diagnostic in request.context.diagnostics if diagnostic.source == "ordnung"]
    return [
        types.CodeAction(title="Order the members", kind=types.CodeActionKind.QuickFix, diagnostics=ours, edit=edit),
        types.CodeAction(title="Order the members", kind=_FIX_ALL, edit=edit),
    ]


def _edits(document: TextDocument) -> list[types.TextEdit]:
    """Return a single whole-document edit only when the text changes."""
    file_result = _file_result(document)
    if file_result is None or not file_result.changed:
        return []

    start = types.Position(line=0, character=0)
    end = types.Position(line=len(document.source.splitlines()), character=0)
    return [types.TextEdit(range=types.Range(start=start, end=end), new_text=file_result.formatted.decode())]


def _file_result(document: TextDocument) -> FileResult | None:
    """Analyze editor text and report configuration errors through the client."""
    path = Path(document.path or document.uri)
    try:
        return analyze_document(path, document.source.encode())
    except ConfigError as error:
        _SERVER.window_show_message(types.ShowMessageParams(type=types.MessageType.Error, message=str(error)))
        return None


def _diagnostic(violation: Violation, line: str) -> types.Diagnostic:
    """A violation, over the rest of its line from where it starts."""
    # the column of `ast` counts bytes of UTF-8, the position of the protocol units of UTF-16
    start = len(line.encode()[: violation.column].decode(errors="ignore").encode("utf-16-le")) // 2
    end = len(line.encode("utf-16-le")) // 2
    return types.Diagnostic(
        range=types.Range(
            start=types.Position(line=violation.line - 1, character=start),
            end=types.Position(line=violation.line - 1, character=end),
        ),
        message=violation.message,
        severity=types.DiagnosticSeverity.Warning,
        code=violation.code,
        source="ordnung",
    )
