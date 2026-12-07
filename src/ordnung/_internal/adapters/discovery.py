"""The Python files ordnung reads: found under the paths given, those excluded left out."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pathspec

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

_SUFFIXES = frozenset((".py", ".pyi"))


class FileFinder:
    """Finds the files under some paths, by patterns of `.gitignore` matched against paths from the working directory."""

    __slots__ = ("_excluded", "_gitignore", "_gitignores", "_root")

    def __init__(self, exclude: Iterable[str], *, root: Path, gitignore: bool) -> None:
        """Take the patterns of what to leave out, the directory their paths start from, and whether `.gitignore` counts.

        With `gitignore`, what a `.gitignore` file at the root or in a directory below it ignores is left out too.
        """
        self._excluded = pathspec.GitIgnoreSpec.from_lines(exclude)
        self._root = root
        self._gitignore = gitignore
        self._gitignores: dict[Path, pathspec.GitIgnoreSpec | None] = {}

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
        relative = path_from_root(path, self._root)
        return _matches(self._excluded, relative, directory=directory) or (
            self._gitignore and self._is_ignored(path.absolute(), directory=directory)
        )

    def _is_ignored(self, path: Path, *, directory: bool) -> bool:
        """Whether a `.gitignore` between the root and the path ignores it.

        shortcut: each `.gitignore` is matched on its own, so a deeper `!pattern` cannot take back what one above
        ignores, and the global one and `.git/info/exclude` are not read; read them as git does if a user needs it.
        """
        root = self._root.absolute()
        return any(
            (spec := self._load_gitignore(parent)) is not None
            and _matches(spec, path.relative_to(parent).as_posix(), directory=directory)
            for parent in reversed(path.parents)
            if parent.is_relative_to(root)
        )

    def _load_gitignore(self, directory: Path) -> pathspec.GitIgnoreSpec | None:
        if directory not in self._gitignores:
            gitignore = directory / ".gitignore"
            lines = gitignore.read_text(encoding="utf-8").splitlines() if gitignore.is_file() else None
            self._gitignores[directory] = None if lines is None else pathspec.GitIgnoreSpec.from_lines(lines)
        return self._gitignores[directory]


def path_from_root(path: Path, root: Path) -> str:
    """A path as the patterns of a root read it: from the root, up with `..` as far as it takes.

    A path on another drive of Windows, which no path from the root reaches, stays whole: no pattern of the root matches it.
    """
    try:
        return path.absolute().relative_to(root.absolute(), walk_up=True).as_posix()
    except ValueError:  # pragma: win32 cover  # another drive of Windows
        return path.absolute().as_posix()


def _matches(spec: pathspec.GitIgnoreSpec, relative: str, *, directory: bool) -> bool:
    """Whether patterns match a path written from where they start; a directory matches with its slash."""
    return spec.match_file(f"{relative}/" if directory else relative)
