"""What ordnung found in order before, kept under the root of each config: a file in order is not read again."""

from __future__ import annotations

import contextlib
from typing import TYPE_CHECKING

import msgspec

if TYPE_CHECKING:
    from pathlib import Path

_DIRECTORY = ".ordnung_cache"
_IGNORE_ALL = "# made by ordnung, which reads it again on the next run\n*\n"


class Cache:
    """The files found in order, each by the fingerprint it had then.

    The entries of a root live in `.ordnung_cache/<version>/in-order.json` under it, beside a `.gitignore` that keeps
    the directory out of git. A file whose fingerprint changed since is read again.
    """

    __slots__ = ("_entries", "_remembered", "_version")

    def __init__(self, version: str) -> None:
        """Take the version of ordnung: the entries of another version are not read."""
        self._version = version
        self._entries: dict[Path, dict[str, str]] = {}  # by root: the fingerprint of each file, by its path from it
        self._remembered: set[Path] = set()

    def holds(self, root: Path, path: Path, fingerprint: str) -> bool:
        """Whether the file was in order when it had this fingerprint."""
        return self._of(root).get(_key(root, path)) == fingerprint

    def remember(self, root: Path, path: Path, fingerprint: str) -> None:
        """Note the file as in order with this fingerprint; `save` writes it."""
        self._of(root)[_key(root, path)] = fingerprint
        self._remembered.add(root)

    def save(self) -> None:
        """Write the entries of each root a file was remembered under; a directory that cannot be written is left."""
        for root in self._remembered:
            with contextlib.suppress(OSError):  # a cache is a shortcut: a run goes on without one
                self._write(root)

    def _write(self, root: Path) -> None:
        directory = root / _DIRECTORY
        (directory / self._version).mkdir(parents=True, exist_ok=True)
        (directory / ".gitignore").write_text(_IGNORE_ALL, encoding="utf-8")
        (directory / self._version / "in-order.json").write_bytes(msgspec.json.encode(self._entries[root]))

    def _of(self, root: Path) -> dict[str, str]:
        if root not in self._entries:
            entries = root / _DIRECTORY / self._version / "in-order.json"
            try:
                self._entries[root] = msgspec.json.decode(entries.read_bytes(), type=dict[str, str])
            except (OSError, msgspec.DecodeError):  # none yet, or not one ordnung wrote: read every file again
                self._entries[root] = {}
        return self._entries[root]


def _key(root: Path, path: Path) -> str:
    return path.absolute().relative_to(root.absolute(), walk_up=True).as_posix()
