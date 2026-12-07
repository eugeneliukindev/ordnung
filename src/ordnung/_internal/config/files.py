"""The files of the config: found up the directories of a file, read, and checked where they come in."""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path
from typing import TYPE_CHECKING, cast

import msgspec

from ordnung._internal.config.builder import SettingsBuilder
from ordnung._internal.config.documents import (
    ConfigError,
    parse_target_version,
    read_document,
    read_requires_python,
    requires_in,
    table_in,
)
from ordnung._internal.config.schema import GroupTable, SettingsTable

if TYPE_CHECKING:
    from ordnung._internal.config.documents import Document

_NAMES = ("ordnung.toml", ".ordnung.toml", "pyproject.toml")  # in one directory, the first found wins
_PYPROJECT = "pyproject.toml"
_ERROR_PLACE = re.compile(r"^(?P<reason>.*) - at `\$\.?(?P<key>[^`]*)`$", re.DOTALL)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class ConfigFile:
    """A file of the config: its settings, and where they come from."""

    builder: SettingsBuilder
    root: Path  # the directory the patterns of `exclude` and of the overrides start from
    source: Path | None  # the file read; `None` for the defaults

    @property
    def table(self) -> SettingsTable:
        """The settings of the config, its preset laid in."""
        return self.builder.table

    def for_file(self, path: Path) -> SettingsBuilder:
        """The settings of a file: those of the config, with each override whose patterns match the file over them."""
        return self.builder.for_file(path.absolute().relative_to(self.root, walk_up=True).as_posix())


class ConfigFiles:
    """The file of the config of each file: the nearest up the directories, or the one given for all."""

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

        return self._load_config_in((path if path.is_dir() else path.parent).absolute())

    def _load_config_in(self, directory: Path) -> ConfigFile:
        if directory not in self._found:
            self._found[directory] = _read_in(directory) or self._inherited(directory)
        return self._found[directory]

    def _inherited(self, directory: Path) -> ConfigFile:
        """The file of the config of a directory with none: that of the directory above, else the defaults.

        The defaults take the target version of a `pyproject.toml` on the way, which has no config of ordnung.
        """
        if directory.parent == directory:
            return ConfigFile(builder=SettingsBuilder(SettingsTable()), root=Path.cwd(), source=None)

        above = self._load_config_in(directory.parent)
        requires = read_requires_python(directory / _PYPROJECT) if above.source is None else None
        return above if requires is None else _with_target_of(above, requires)


def read_config_file(path: Path) -> ConfigFile:
    """A file of the config given outright: a `pyproject.toml` with `[tool.ordnung]`, or a file of ordnung alone.

    Raises `ConfigError` when the file is no config ordnung can take.
    """
    builder = _read(path)
    if builder is None:
        raise ConfigError(path=path, key="tool.ordnung", reason="the file has no table [tool.ordnung]")

    return ConfigFile(builder=builder, root=path.absolute().parent, source=path)


def _read_in(directory: Path) -> ConfigFile | None:
    for name in _NAMES:
        path = directory / name
        builder = _read(path) if path.is_file() else None
        if builder is not None:
            return ConfigFile(builder=builder, root=directory, source=path)

    return None


def _read(path: Path) -> SettingsBuilder | None:
    """The settings of a file of the config; `None` for a `pyproject.toml` with no `[tool.ordnung]`."""
    document = read_document(path)
    written: object = table_in(document, "tool").get("ordnung") if path.name == _PYPROJECT else document
    if written is None:
        return None

    prefix = "tool.ordnung." if path.name == _PYPROJECT else ""
    try:
        written_table = msgspec.convert(written, SettingsTable)
    except msgspec.ValidationError as error:
        raise _config_error(path, prefix, written, error) from error

    builder = SettingsBuilder(written_table)
    mistake = builder.mistake()
    if mistake is not None:
        raise ConfigError(path=path, key=f"{prefix}{mistake.key}", reason=mistake.reason)

    if "target-version" in cast("Document", written):  # msgspec took it: a table
        return builder
    requires = (
        requires_in(document, path) if path.name == _PYPROJECT else read_requires_python(path.parent / _PYPROJECT)
    )
    if requires is None:
        return builder
    return SettingsBuilder(msgspec.structs.replace(written_table, target_version=parse_target_version(requires)))


def _with_target_of(config_file: ConfigFile, requires: str) -> ConfigFile:
    """The defaults with the target version of a `pyproject.toml` that has no config of ordnung."""
    table = msgspec.structs.replace(config_file.table, target_version=parse_target_version(requires))
    return dataclasses.replace(config_file, builder=SettingsBuilder(table))


def _config_error(path: Path, prefix: str, written: object, error: msgspec.ValidationError) -> ConfigError:
    """The error of msgspec as the user reads it: the key dotted, the name of a group in place of `[...]`."""
    found = _ERROR_PLACE.match(str(error))
    reason, key = (found["reason"], found["key"]) if found else (str(error), "")

    for scope in ("module", "class"):
        if key.startswith(f"{scope}.groups[...]"):
            rest = key.removeprefix(f"{scope}.groups[...]")
            groups = table_in(table_in(cast("Document", written), scope), "groups")
            key = f"{scope}.groups.{_failing_name(groups, GroupTable)}{rest}"

    return ConfigError(path=path, key=(prefix + key).rstrip("."), reason=reason)


def _failing_name(written: Document, struct: type[msgspec.Struct]) -> str:
    """The name of the first of the tables written, of names the user chose, that its struct does not take."""
    tables: dict[str, object] = {name: entry for name, entry in written.items() if isinstance(entry, dict)}
    return next(name for name, entry in tables.items() if not _converts_to(entry, struct))


def _converts_to(written: object, struct: type[msgspec.Struct]) -> bool:
    try:
        msgspec.convert(written, struct)
    except msgspec.ValidationError:
        return False
    return True
