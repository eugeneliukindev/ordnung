"""The documents of TOML the config is read from, and what a `pyproject.toml` tells besides `[tool.ordnung]`."""

from __future__ import annotations

import re
import tomllib
from typing import TYPE_CHECKING, cast

from ordnung._internal.source.names import TargetVersion

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

type Document = Mapping[
    str, object
]  # a document of TOML, as tomllib reads it: what is in it is checked where it is read

_LOWER_BOUND = re.compile(r"^\s*(>=|>|~=|==)\s*3\.(?P<minor>\d+)")  # of a specifier of `requires-python`


class ConfigError(Exception):
    """A config ordnung cannot take: the file, the key and why."""

    def __init__(self, *, path: Path, key: str, reason: str) -> None:
        """Take the file of the config, the key in it, dotted from the top of the file, and the reason."""
        super().__init__(f"{path}: {key}: {reason}" if key else f"{path}: {reason}")

        self.path = path
        self.key = key
        self.reason = reason


def read_document(path: Path) -> Document:
    """The document of a file of TOML.

    Raises `ConfigError` when it is no TOML.
    """
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(path=path, key="", reason=str(error)) from error


def read_requires_python(pyproject: Path) -> str | None:
    """The `requires-python` of a `pyproject.toml`, if the file is there and sets it."""
    if not pyproject.is_file():
        return None

    return requires_in(read_document(pyproject), pyproject)


def requires_in(document: Document, pyproject: Path) -> str | None:
    """The `requires-python` of the document of a `pyproject.toml`, if it sets it.

    Raises `ConfigError` when it is no string.
    """
    requires = table_in(document, "project").get("requires-python")

    if requires is not None and not isinstance(requires, str):
        raise ConfigError(path=pyproject, key="project.requires-python", reason="a string is expected")
    return requires


def table_in(document: Document, key: str) -> Document:
    """The table at a key of a document; an empty one when the key is not there or holds no table."""
    table = document.get(key)
    return cast("Document", table) if isinstance(table, dict) else {}


def parse_target_version(requires: str) -> TargetVersion:
    """The oldest Python `requires-python` allows, as the nearest target version not above it.

    The highest bound from below of its specifiers wins; below 3.12, or with no bound from below, it is 3.12: there
    annotations are evaluated at once, which keeps the most in place.
    """
    bounds = (_LOWER_BOUND.match(specifier) for specifier in requires.split(","))
    lowest = max((int(bound["minor"]) for bound in bounds if bound is not None), default=0)

    versions = list(TargetVersion)
    return next((version for version in reversed(versions) if version.minor <= lowest), versions[0])
