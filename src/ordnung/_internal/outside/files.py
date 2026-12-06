"""The Python files ordnung reads: found under the paths given, those excluded left out."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pathspec

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

_SUFFIXES = frozenset((".py", ".pyi"))


class Files:
    """Finds the files under some paths, by patterns of `.gitignore` matched against paths from the working directory."""

    __slots__ = ("_excluded", "_root")

    def __init__(self, exclude: Iterable[str], *, root: Path) -> None:
        """Take the patterns of what to leave out, and the directory their paths start from."""
        self._excluded = pathspec.GitIgnoreSpec.from_lines(exclude)
        self._root = root

    def find(self, paths: Iterable[Path], *, force_exclude: bool) -> Iterator[Path]:
        """The Python files under the paths, in order; a file named outright is read unless `force_exclude`."""
        for path in paths:
            if path.is_dir():
                yield from self._walk(path)
            elif not (force_exclude and self._is_excluded(path, directory=False)):
                yield path

    def _walk(self, top: Path) -> Iterator[Path]:
        for directory, subdirectories, names in top.walk():
            subdirectories[:] = sorted(  # noqa: WPS362, WPS478 - `Path.walk` goes into what its list holds
                name for name in subdirectories if not self._is_excluded(directory / name, directory=True)
            )

            yield from (
                directory / name
                for name in sorted(names)
                if Path(name).suffix in _SUFFIXES and not self._is_excluded(directory / name, directory=False)
            )

    def _is_excluded(self, path: Path, *, directory: bool) -> bool:
        relative = path.absolute().relative_to(self._root.absolute(), walk_up=True).as_posix()
        return self._excluded.match_file(f"{relative}/" if directory else relative)
