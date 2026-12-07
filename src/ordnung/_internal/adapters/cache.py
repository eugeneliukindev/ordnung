"""The files ordnung found in order on an earlier run, kept on disk: such a file, unchanged, is not read again."""

from __future__ import annotations

import hashlib
import shutil
from contextlib import suppress
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Self

import msgspec

from ordnung._internal.adapters.discovery import path_from_root

_DIRECTORY = ".ordnung_cache"
_IGNORE_ALL = "# made by ordnung, which reads it again on the next run\n*\n"
# the mark that tells backups and other tools the directory is a cache: https://bford.info/cachedir/
_CACHEDIR_TAG = "Signature: 8a477f597d28d172789f06886806bc55\n# a cache of ordnung\n"


@dataclass(frozen=True, slots=True, kw_only=True)
class FileState:
    """A file as a run sees it: where it is, and a digest of its source and of the settings it is read by."""

    # of its config: the cache lives there
    root: Path
    path: Path
    digest: str

    @classmethod
    def from_source(cls, root: Path, path: Path, *, settings: bytes, source: bytes) -> Self:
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
        stored = directory / self._version
        stored.mkdir(parents=True, exist_ok=True)
        (directory / ".gitignore").write_text(_IGNORE_ALL, encoding="utf-8")
        (directory / "CACHEDIR.TAG").write_text(_CACHEDIR_TAG, encoding="utf-8")

        # a file removed or renamed since leaves no entry behind
        digests = {key: digest for key, digest in self._digests[root].items() if (root / key).is_file()}
        # written aside and moved in at once: a run that stops halfway leaves the entries as they were
        with NamedTemporaryFile(dir=stored, prefix="in-order.", suffix=".partial", delete_on_close=False) as partial:
            partial.write(msgspec.json.encode(digests))
            partial.close()
            Path(partial.name).replace(stored / "in-order.json")

        # what another version found is never read again
        for other in directory.iterdir():
            if other.is_dir() and other.name != self._version:
                shutil.rmtree(other, ignore_errors=True)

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
    return path_from_root(state.path, state.root)
