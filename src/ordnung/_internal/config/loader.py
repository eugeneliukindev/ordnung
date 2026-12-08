"""The files of the config: found up the directories of a file, read as TOML, and checked where they come in."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, replace
from pathlib import Path
from typing import TYPE_CHECKING, cast

import msgspec

from ordnung._internal.adapters.discovery import FileFinder, path_from_root
from ordnung._internal.config.builder import FileSettings
from ordnung._internal.config.schema import GroupTable, SettingsTable
from ordnung._internal.source.file import TargetVersion

if TYPE_CHECKING:
    from collections.abc import Mapping

# a document of TOML, as tomllib reads it: what is in it is checked where it is read
type Document = Mapping[str, object]
# in one directory, the first found wins
_NAMES = ("ordnung.toml", ".ordnung.toml", "pyproject.toml")
_PYPROJECT = "pyproject.toml"
_LOWER_BOUND = re.compile(r"^\s*(>=|>|~=|==)\s*3\.(?P<minor>\d+)")
_ERROR_PLACE = re.compile(r"^(?P<reason>.*) - at `\$\.?(?P<key>[^`]*)`$", re.DOTALL)


class ConfigError(Exception):
    """A config ordnung cannot take: the file, the key and why."""

    def __init__(self, *, path: Path, key: str, reason: str) -> None:
        """Take the file of the config, the key in it, dotted from the top of the file, and the reason."""
        super().__init__(f"{path}: {key}: {reason}" if key else f"{path}: {reason}")

        self.path = path
        self.key = key
        self.reason = reason


@dataclass(frozen=True, slots=True, kw_only=True)
class ConfigFile:
    """A config file: its settings, and where they come from."""

    settings: FileSettings
    # the directory the patterns of `exclude` and of the overrides start from
    root: Path
    # the file read; `None` for the defaults
    source: Path | None

    @property
    def table(self) -> SettingsTable:
        """The settings of the config, its preset laid in."""
        return self.settings.table

    def for_file(self, path: Path) -> FileSettings:
        """The settings of a file: those of the config, with each override whose patterns match the file over them."""
        return self.settings.for_file(path_from_root(path, self.root))

    def file_finder(self, *, exclude: tuple[str, ...], extend_exclude: tuple[str, ...]) -> FileFinder:
        """The finder of the files under the config, with the patterns of a run over its own.

        `exclude`, when given, stands in place of the patterns of the config; `extend_exclude` adds to them.
        """
        patterns = (*(exclude or self.table.exclude), *self.table.extend_exclude, *extend_exclude)
        return FileFinder(patterns, root=self.root, gitignore=self.table.respect_gitignore)


class ConfigFiles:
    """Each file's config file: the nearest one up the directories, or the one given for all."""

    __slots__ = ("_found", "_given")

    def __init__(self, given: Path | None) -> None:
        """Take the file of the config given outright, if any: it applies to every file, and none is searched.

        Raises `ConfigError` when the file given is no config ordnung can take.
        """
        self._given = None if given is None else read_config_file(given)

        self._found: dict[Path, ConfigFile] = {}

    def find(self, path: Path) -> ConfigFile:
        """The file of the config of a file or a directory; the defaults when no directory above it has one.

        Raises `ConfigError` when the nearest file is one ordnung cannot take.
        """
        if self._given is not None:
            return self._given

        return self._read_config_in((path if path.is_dir() else path.parent).absolute())

    def _read_config_in(self, directory: Path) -> ConfigFile:
        if directory not in self._found:
            self._found[directory] = _read_in(directory) or self._inherited(directory)
        return self._found[directory]

    def _inherited(self, directory: Path) -> ConfigFile:
        """The file of the config of a directory with none: that of the directory above, else the defaults.

        The defaults take the target version of a `pyproject.toml` on the way, which has no config of ordnung.
        """
        if directory.parent == directory:
            return ConfigFile(settings=FileSettings(SettingsTable()), root=Path.cwd(), source=None)

        above = self._read_config_in(directory.parent)
        requires = _read_requires_python(directory / _PYPROJECT) if above.source is None else None
        return above if requires is None else _with_target(above, requires)


def read_config_file(path: Path) -> ConfigFile:
    """A file of the config given outright: a `pyproject.toml` with `[tool.ordnung]`, or a file of ordnung alone.

    Raises `ConfigError` when the file is no config ordnung can take.
    """
    settings = _read(path)
    if settings is None:
        raise ConfigError(path=path, key="tool.ordnung", reason="the file has no table [tool.ordnung]")

    return ConfigFile(settings=settings, root=path.absolute().parent, source=path)


def _read_document(path: Path) -> Document:
    """The document of a file of TOML.

    Raises `ConfigError` when it is no TOML.
    """
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(path=path, key="", reason=str(error)) from error


def _read_requires_python(pyproject: Path) -> str | None:
    """The `requires-python` of a `pyproject.toml`, if the file is there and sets it."""
    if not pyproject.is_file():
        return None

    return _requires_in(_read_document(pyproject), pyproject)


def _requires_in(document: Document, pyproject: Path) -> str | None:
    """The `requires-python` of the document of a `pyproject.toml`, if it sets it.

    Raises `ConfigError` when it is no string.
    """
    requires = _table_in(document, "project").get("requires-python")

    if requires is not None and not isinstance(requires, str):
        raise ConfigError(path=pyproject, key="project.requires-python", reason="a string is expected")
    return requires


def _table_in(document: Document, key: str) -> Document:
    """The table at a key of a document; an empty one when the key is not there or holds no table."""
    table = document.get(key)
    return cast("Document", table) if isinstance(table, dict) else {}


def _parse_target_version(requires: str) -> TargetVersion:
    """The oldest Python `requires-python` allows, as the nearest target version not above it.

    The highest bound from below of its specifiers wins; below 3.12, or with no bound from below, it is 3.12: there
    annotations are evaluated at once, which keeps the most in place.
    """
    bounds = (_LOWER_BOUND.match(specifier) for specifier in requires.split(","))
    lowest = max((int(bound["minor"]) for bound in bounds if bound is not None), default=0)

    versions = list(TargetVersion)
    return next((version for version in reversed(versions) if version.minor <= lowest), versions[0])


def _read_in(directory: Path) -> ConfigFile | None:
    for name in _NAMES:
        path = directory / name
        settings = _read(path) if path.is_file() else None
        if settings is not None:
            return ConfigFile(settings=settings, root=directory, source=path)

    return None


def _read(path: Path) -> FileSettings | None:
    """The settings of a file of the config; `None` for a `pyproject.toml` with no `[tool.ordnung]`."""
    document = _read_document(path)
    written: object = _table_in(document, "tool").get("ordnung") if path.name == _PYPROJECT else document
    if written is None:
        return None

    prefix = "tool.ordnung." if path.name == _PYPROJECT else ""
    try:
        written_table = msgspec.convert(written, SettingsTable)
    except msgspec.ValidationError as error:
        raise _config_error(path, prefix, written, error) from error

    settings = FileSettings(written_table)
    mistake = settings.mistake()
    if mistake is not None:
        raise ConfigError(path=path, key=f"{prefix}{mistake.key}", reason=mistake.reason)

    # msgspec took it: a table
    if "target-version" in cast("Document", written):
        return settings
    requires = (
        _requires_in(document, path) if path.name == _PYPROJECT else _read_requires_python(path.parent / _PYPROJECT)
    )
    if requires is None:
        return settings
    return FileSettings(msgspec.structs.replace(written_table, target_version=_parse_target_version(requires)))


def _with_target(config_file: ConfigFile, requires: str) -> ConfigFile:
    """The defaults with the target version of a `pyproject.toml` that has no config of ordnung."""
    table = msgspec.structs.replace(config_file.table, target_version=_parse_target_version(requires))
    return replace(config_file, settings=FileSettings(table))


def _config_error(path: Path, prefix: str, written: object, error: msgspec.ValidationError) -> ConfigError:
    """The error of msgspec as the user reads it: the key dotted, the name of a group in place of `[...]`."""
    found = _ERROR_PLACE.match(str(error))
    reason, key = (found["reason"], found["key"]) if found else (str(error), "")

    for scope in ("module", "class"):
        if key.startswith(f"{scope}.groups[...]"):
            rest = key.removeprefix(f"{scope}.groups[...]")
            groups = _table_in(_table_in(cast("Document", written), scope), "groups")
            key = f"{scope}.groups.{_first_invalid_name(groups, GroupTable)}{rest}"

    return ConfigError(path=path, key=(prefix + key).rstrip("."), reason=reason)


def _first_invalid_name(written: Document, struct: type[msgspec.Struct]) -> str:
    """The name of the first of the tables written, of names the user chose, that its struct does not take."""
    tables: dict[str, object] = {name: entry for name, entry in written.items() if isinstance(entry, dict)}
    return next(name for name, entry in tables.items() if not _is_valid(entry, struct))


def _is_valid(written: object, struct: type[msgspec.Struct]) -> bool:
    try:
        msgspec.convert(written, struct)
    except msgspec.ValidationError:
        return False
    return True
