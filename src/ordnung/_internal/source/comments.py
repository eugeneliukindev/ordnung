"""The comments ordnung obeys: `# ordnung: <word>`, and a noqa alone or with a code of ordnung."""

from __future__ import annotations

import re
from enum import StrEnum

CODE_PREFIX = "ORD"

_PRAGMA = r"#\s*ordnung:\s*(?P<word>[a-z-]+)\s*$"
_PRAGMA_ALONE = re.compile(rf"^[ \t]*{_PRAGMA}".encode(), re.MULTILINE)
_NOQA = re.compile(r"#\s*noqa(?::\s*(?P<codes>[A-Z]+[0-9]+(?:[,\s]+[A-Z]+[0-9]+)*))?", re.IGNORECASE)


class Pragma(StrEnum):
    """A word of `# ordnung: <word>`."""

    OFF = "off"
    ON = "on"
    SKIP_FILE = "skip-file"


def parse_pragma(comment: str) -> str | None:
    """The word of a `# ordnung: <word>` comment, as `off`, known or not; `None` for another comment."""
    found = re.match(_PRAGMA, comment)
    return None if found is None else found["word"]


def skips_file(source: bytes) -> bool:
    """Whether a line of a source is `# ordnung: skip-file` alone; fallback for broken files."""
    return any(found["word"].decode() == Pragma.SKIP_FILE for found in _PRAGMA_ALONE.finditer(source))


def is_noqa(comment: str, *, explicit: bool = False) -> bool:
    """A suppression with an ORD code, or a bare noqa when explicit codes are optional."""
    found = _NOQA.search(comment)
    if found is None:
        return False

    codes = found["codes"]
    if codes is None:
        return not explicit
    return any(code.upper().startswith(CODE_PREFIX) for code in re.split(r"[,\s]+", codes))
