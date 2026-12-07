"""The files ordnung found in order on an earlier run, kept on disk: such a file, unchanged, is not read again."""

from __future__ import annotations

import hashlib
from contextlib import suppress
from dataclasses import dataclass
from typing import TYPE_CHECKING, Self

import msgspec

if TYPE_CHECKING:
    from pathlib import Path

_DIRECTORY = ".ordnung_cache"
_IGNORE_ALL = "# made by ordnung, which reads it again on the next run\n*\n"


@dataclass(frozen=True, slots=True, kw_only=True)
class FileState:
    """A file as a run sees it: where it is, and a digest of its source and of the settings it is read by."""

    # of its config: the cache lives there
    root: Path
    path: Path
    digest: str

    @classmethod
    def of(cls, root: Path, path: Path, *, settings: bytes, source: bytes) -> Self:
        """The state of a file by its source and the settings it is read by, written out as bytes."""
        return cls(root=root, path=path, digest=hashlib.sha256(b"\0".join((settings, source))).hexdigest())


class Cache:
    """The files found in order, each by the digest it had then.

    The entries of a root live in `.ordnung_cache/<version>/in-order.json` under it, beside a `.gitignore` that keeps
    the directory out of git.
    """

    __slots__ = ("_digests", "_remembered", "_version")

    def __init__(self, version: str) -> None:
        """Take the version of ordnung: what another version found is not trusted."""
        self._version = version
        # by root: the digest of each file in order, by its path
        self._digests: dict[Path, dict[str, str]] = {}
        self._remembered: set[Path] = set()

    def knows_in_order(self, state: FileState) -> bool:
        """Whether the file was in order when it was as it is now."""
        return self._load_digests(state.root).get(_key(state)) == state.digest

    def remember_in_order(self, state: FileState) -> None:
        """Note the file as in order as it is now; `save` writes it."""
        self._load_digests(state.root)[_key(state)] = state.digest
        self._remembered.add(state.root)

    def save(self) -> None:
        """Write what was remembered under each root; a root that cannot be written is left as it was."""
        for root in self._remembered:
            # a cache is a shortcut: a run goes on without one
            with suppress(OSError):
                self._write(root)

    def _write(self, root: Path) -> None:
        directory = root / _DIRECTORY
        (directory / self._version).mkdir(parents=True, exist_ok=True)
        (directory / ".gitignore").write_text(_IGNORE_ALL, encoding="utf-8")
        (directory / self._version / "in-order.json").write_bytes(msgspec.json.encode(self._digests[root]))

    def _load_digests(self, root: Path) -> dict[str, str]:
        if root not in self._digests:
            stored = root / _DIRECTORY / self._version / "in-order.json"
            try:
                self._digests[root] = msgspec.json.decode(stored.read_bytes(), type=dict[str, str])
            except (OSError, msgspec.DecodeError):
                # none yet, or not one ordnung wrote: read every file again
                self._digests[root] = {}
        return self._digests[root]


class NoCache:
    """A cache that knows no file: each file is read, and nothing is written."""

    __slots__ = ()

    def knows_in_order(self, _state: FileState) -> bool:
        """No file is known."""
        return False

    def remember_in_order(self, _state: FileState) -> None:
        """Nothing is remembered."""

    def save(self) -> None:
        """Nothing is written."""


def _key(state: FileState) -> str:
    return state.path.absolute().relative_to(state.root.absolute(), walk_up=True).as_posix()
