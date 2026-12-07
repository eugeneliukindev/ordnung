"""The comments ordnung obeys: `# ordnung: <word>`, and a noqa alone or with a code of ordnung."""

from __future__ import annotations

import re

CODE_PREFIX = "ORD"  # the codes of the violations of ordnung start with it

_PRAGMA = r"#\s*ordnung:\s*(?P<word>[a-z-]+)\s*$"
_PRAGMA_ALONE = re.compile(rf"^[ \t]*{_PRAGMA}".encode(), re.MULTILINE)
# a noqa, alone or with codes, as flake8 and ruff read it
_NOQA = re.compile(r"#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:[,\s]+[A-Z]+[0-9]+)*))?", re.IGNORECASE)


def parse_pragma(comment: str) -> str | None:
    """The word of a `# ordnung: <word>` comment, as `off`; `None` for another comment."""
    found = re.match(_PRAGMA, comment)
    return None if found is None else found["word"]


def skips_file(source: bytes) -> bool:
    """Whether a line of a source is `# ordnung: skip-file` alone; read before parsing, so a broken file is skipped too."""
    return any(found["word"] == b"skip-file" for found in _PRAGMA_ALONE.finditer(source))


def is_noqa(comment: str) -> bool:
    """Whether a comment holds a noqa for ordnung: alone, or with a code of ordnung among its codes.

    A noqa with the codes of other linters alone leaves the member to ordnung.
    """
    found = _NOQA.search(comment)
    if found is None:
        return False
    if found["codes"] is None:
        return True
    return any(code.upper().startswith(CODE_PREFIX) for code in re.split(r"[,\s]+", found["codes"]))
