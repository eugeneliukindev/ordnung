"""Discover configuration files and translate TOML errors into file-specific diagnostics."""

from __future__ import annotations

import re
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, cast

import msgspec

from ordnung._internal.adapters.discovery import FileFilter, path_from_root
from ordnung._internal.config.resolver import ConfigResolver, ResolvedConfig
from ordnung._internal.config.schema import ClassOrderConfig, Config
from ordnung._internal.config.validation import ConfigValidationError
from ordnung._internal.layout import GroupConfig
from ordnung._internal.source.file import TargetVersion

if TYPE_CHECKING:
    from collections.abc import Mapping

    from ordnung._internal.adapters.discovery import FileSelection

# a document of TOML, as tomllib reads it: what is in it is checked where it is read
type Document = Mapping[str, object]
# in one directory, the first found wins
_NAMES = ("ordnung.toml", ".ordnung.toml", "pyproject.toml")
_PYPROJECT = "pyproject.toml"
_LOWER_BOUND = re.compile(r"^\s*(>=|>|~=|==)\s*3\.(?P<minor>\d+)")
_ERROR_PLACE = re.compile(r"^(?P<reason>.*) - at `\$\.?(?P<key>[^`]*)`$", re.DOTALL)


class ConfigError(Exception):
    """A user-facing configuration error with its path and dotted key."""

    def __init__(self, *, path: Path, key: str, reason: str) -> None:
        """Include the file path and optional dotted key in the error message."""
        super().__init__(f"{path}: {key}: {reason}" if key else f"{path}: {reason}")

        self.path = path
        self.key = key
        self.reason = reason


class ConfigFile:
    """Resolve project-relative paths and identify the source of configuration errors."""

    __slots__ = ("_config", "_resolver", "root", "source")

    def __init__(self, config: Config, *, root: Path, source: Path | None) -> None:
        """Attach file context to validation failures."""
        self.root = root
        self.source = source
        self._config = config
        try:
            self._resolver = ConfigResolver(config)
        except ConfigValidationError as error:
            raise self._error(error) from error

    def resolve_for(self, path: Path) -> ResolvedConfig:
        """Return the same effective settings for execution and display."""
        try:
            return self._resolver.resolve_for(path_from_root(path, self.root))
        except ConfigValidationError as error:
            raise self._error(error, target=path) from error

    def file_filter(self, *, exclude: tuple[str, ...], extend_exclude: tuple[str, ...]) -> FileFilter:
        """Combine configured exclusions with command-line options.

        `exclude`, when given, stands in place of the patterns of the config; `extend_exclude` adds to them.
        """
        patterns = (*(exclude or self._config.exclude), *self._config.extend_exclude, *extend_exclude)
        return FileFilter(patterns, root=self.root, gitignore=self._config.respect_gitignore)

    def _error(self, error: ConfigValidationError, *, target: Path | None = None) -> ConfigError:
        path = self.source or self.root
        prefix = "tool.ordnung." if path.name == _PYPROJECT else ""
        reason = error.reason if target is None else f"{error.reason} (for {target})"
        return ConfigError(path=path, key=f"{prefix}{error.key}", reason=reason)


class ConfigLoader:
    """Cache the nearest configuration per directory or use one explicitly selected file."""

    __slots__ = ("_found", "_given")

    def __init__(self, given: Path | None = None) -> None:
        """Use an explicit configuration for all paths, or discover settings per directory."""
        self._given = None if given is None else read_config_file(given)

        self._found: dict[Path, ConfigFile] = {}

    def find(self, path: Path) -> ConfigFile:
        """Find the nearest configuration or fall back to defaults."""
        if self._given is not None:
            return self._given

        return self._read_config_in((path if path.is_dir() else path.parent).absolute())

    def excludes(self, path: Path) -> bool:
        """Apply the same exclusions to an editor document as to a discovered file."""
        return self.find(path).file_filter(exclude=(), extend_exclude=()).excludes(path)

    def find_files(self, selection: FileSelection) -> list[Path]:
        """Apply the nearest configuration at each level of the directory walk."""
        filters: dict[ConfigFile, FileFilter] = {}

        def filter_for(directory: Path) -> FileFilter:  # noqa: WPS430 - the cache belongs to one walk
            config = self.find(directory)
            if config not in filters:
                filters[config] = config.file_filter(exclude=selection.exclude, extend_exclude=selection.extend_exclude)
            return filters[config]

        return selection.find(filter_for)

    def _read_config_in(self, directory: Path) -> ConfigFile:
        if directory not in self._found:
            self._found[directory] = _read_in(directory) or self._inherited(directory)
        return self._found[directory]

    def _inherited(self, directory: Path) -> ConfigFile:
        """Inherit parent settings and infer the target Python version when using defaults."""
        if directory.parent == directory:
            return ConfigFile(Config(), root=Path.cwd(), source=None)

        above = self._read_config_in(directory.parent)
        requires = _read_requires_python(directory / _PYPROJECT) if above.source is None else None
        return above if requires is None else _with_target_version(above, requires)


def read_config_file(path: Path) -> ConfigFile:
    """Read an explicit configuration and reject a pyproject without `[tool.ordnung]`."""
    settings = _read(path)
    if settings is None:
        raise ConfigError(path=path, key="tool.ordnung", reason="the file has no table [tool.ordnung]")

    return ConfigFile(settings, root=path.absolute().parent, source=path)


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
            return ConfigFile(settings, root=directory, source=path)

    return None


def _read(path: Path) -> Config | None:
    """Return project settings or `None` for an unrelated pyproject."""
    document = _read_document(path)
    written: object = _table_in(document, "tool").get("ordnung") if path.name == _PYPROJECT else document
    if written is None:
        return None

    written = _canonical_preset(written)

    prefix = "tool.ordnung." if path.name == _PYPROJECT else ""
    try:
        written_table = msgspec.convert(written, Config)
    except msgspec.ValidationError as error:
        raise _config_error(path, prefix, written, error) from error

    # msgspec took it: a table
    if "target-version" in cast("Document", written):
        return written_table
    requires = (
        _requires_in(document, path) if path.name == _PYPROJECT else _read_requires_python(path.parent / _PYPROJECT)
    )
    if requires is None:
        return written_table
    return msgspec.structs.replace(written_table, target_version=_parse_target_version(requires))


def _with_target_version(config_file: ConfigFile, requires: str) -> ConfigFile:
    """The defaults with the target version of a `pyproject.toml` that has no config of ordnung."""
    return ConfigFile(Config(target_version=_parse_target_version(requires)), root=config_file.root, source=None)


def _config_error(path: Path, prefix: str, written: object, error: msgspec.ValidationError) -> ConfigError:
    """The error of msgspec as the user reads it: the key dotted, the name of a group in place of `[...]`."""
    found = _ERROR_PLACE.match(str(error))
    reason, key = (found["reason"], found["key"]) if found else (str(error), "")

    hints = {
        "group-order": "replace `group-order` with `order`",
        "extend-builtin": 'use `builtin = ["...", "pytest"]` to extend the preset',
        "overrides": "define class.orders.<name> and select it with class.rules",
    }
    for old, hint in hints.items():
        if reason == f"Object contains unknown field `{old}`":
            reason = f"{reason}, {hint}"

    key = _named_key(key, cast("Document", written))
    return ConfigError(path=path, key=(prefix + key).rstrip("."), reason=reason)


def _named_key(key: str, written: Document) -> str:
    """Replace msgspec dictionary placeholders with order and group names."""
    if key.startswith("class.orders[...]"):
        orders = _table_in(_table_in(written, "class"), "orders")
        name = _first_invalid_name(orders, ClassOrderConfig)
        key = key.replace("orders[...]", f"orders.{name}", 1)
        if ".groups[...]" in key:
            local = _table_in(_table_in(orders, name), "groups")
            key = key.replace("groups[...]", f"groups.{_first_invalid_name(local, GroupConfig)}", 1)

    for scope in ("module", "class"):
        if key.startswith(f"{scope}.groups[...]"):
            rest = key.removeprefix(f"{scope}.groups[...]")
            groups = _table_in(_table_in(written, scope), "groups")
            key = f"{scope}.groups.{_first_invalid_name(groups, GroupConfig)}{rest}"

    return key


def _first_invalid_name(written: Document, struct: type[msgspec.Struct]) -> str:
    """Find the first user-defined table that fails schema validation."""
    return next(name for name, entry in written.items() if not _is_valid(entry, struct))


def _is_valid(written: object, struct: type[msgspec.Struct]) -> bool:
    try:
        msgspec.convert(written, struct)
    except msgspec.ValidationError:
        return False
    return True


def _canonical_preset(written: object) -> object:
    if isinstance(written, dict):
        document = cast("Mapping[str, object]", written)
        if document.get("preset") == "pep8":
            return {**document, "preset": "minimal"}
        return document
    return written
