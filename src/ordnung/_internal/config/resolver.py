"""Resolve preset defaults, project settings and matching file overrides in that order."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import msgspec
import pathspec
from msgspec.structs import replace

from ordnung._internal.config.compiler import compile_settings
from ordnung._internal.config.integrations import BUILTIN_ORDERS
from ordnung._internal.config.presets import PRESETS
from ordnung._internal.config.schema import PRESET_ORDER, ClassOrderConfig, NestedOrderConfig, entry_name, names_in
from ordnung._internal.config.validation import ConfigValidationError, validate_group_usage

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.adapters.formatters import FormatterName
    from ordnung._internal.config.schema import ClassConfig, Config, FileOverrideConfig, OrderConfig
    from ordnung._internal.reorder import Settings


@dataclass(frozen=True, slots=True)
class ResolvedConfig:
    """Validated options and compiled rules shared by files with the same overrides."""

    _config: Config
    settings: Settings
    encoded: bytes

    @property
    def formatter(self) -> FormatterName:
        """Return the configured formatter for this file."""
        return self._config.formatter

    def to_toml(self) -> str:
        """Render the effective configuration without reapplying overrides on reload."""
        return msgspec.toml.encode(active_config(self._config)).decode()


class ConfigResolver:
    """Compile each distinct combination of matching patterns once per configuration."""

    __slots__ = ("_config", "_patterns", "_resolved")

    def __init__(self, config: Config) -> None:
        """Validate declarations even when no path selects a particular override."""
        self._config = config
        self._patterns = tuple(pathspec.GitIgnoreSpec.from_lines(layer.files) for layer in config.file_overrides)
        base = resolve(config)
        self._resolved: dict[tuple[int, ...], ResolvedConfig] = {(): _compile(base)}
        _validate_overrides(config, base)

    def resolve_for(self, relative: str) -> ResolvedConfig:
        """Apply all matching overrides in order and validate the resulting configuration."""
        indices = tuple(index for index, pattern in enumerate(self._patterns) if pattern.match_file(relative))
        if indices not in self._resolved:
            layers = [self._config.file_overrides[index] for index in indices]
            self._resolved[indices] = _compile(resolve(self._config, layers))

        return self._resolved[indices]


def resolve(config: Config, overrides: Sequence[FileOverrideConfig] = ()) -> Config:
    """Expand each order against its previous value, including any earlier file overrides."""
    preset = PRESETS[config.preset]
    module = _overlay(preset.module, config.module)
    classes = _merge_class_config(preset.class_, config.class_)

    for override in overrides:
        changes = {
            field: value
            for field in override.__struct_fields__
            if field not in {"files", "module", "class_"} and (value := getattr(override, field)) is not None
        }
        config = replace(config, **changes)

        if override.module is not None:
            module = _overlay(module, override.module)

        if override.class_ is not None:
            classes = _merge_class_config(classes, override.class_)

    return replace(config, module=module, class_=classes, file_overrides=())


def active_config(config: Config) -> Config:
    """Export a standalone configuration containing only groups used in this file."""
    module = _active_groups(config.module)
    classes = config.class_
    orders = {name: _active_groups(order) for name, order in classes.orders.items()}
    class_groups = set(names_in(classes.order or ()))
    for definition in orders.values():
        class_groups.update(names_in(definition.order or ()))

    groups = {name: group for name, group in classes.groups.items() if name in class_groups}
    return replace(config, module=module, class_=replace(classes, orders=orders, groups=groups))


def _active_groups[T: OrderConfig](config: T) -> T:
    listed = set(names_in(config.order or ()))
    return replace(config, groups={key: group for key, group in config.groups.items() if key in listed})


def _overlay[T: OrderConfig](base: T, layer: T) -> T:
    return replace(
        base,
        order=_expand_order(layer.order, base.order or ()),
        groups={**base.groups, **layer.groups},
    )


def _merge_class_config(base: ClassConfig, layer: ClassConfig) -> ClassConfig:
    classes = _overlay(base, layer)
    orders = base.orders.copy()

    for name, definition in layer.orders.items():
        previous = orders.get(name)
        if previous is None:
            shipped = BUILTIN_ORDERS.get(name)
            inherited = None if shipped is None else shipped.order
            previous = ClassOrderConfig(order=classes.order if inherited is None else inherited)
        orders[name] = _merge_named_order(previous, definition)

    return replace(
        classes,
        orders=orders,
        builtin=_merge_builtins(base, layer),
        rules=base.rules if layer.rules is None else layer.rules,
    )


def _merge_named_order(previous: ClassOrderConfig, definition: ClassOrderConfig) -> ClassOrderConfig:
    """Merge a named order without discarding earlier local definitions."""
    order = _expand_order(definition.order, previous.order or ())

    return replace(
        previous,
        order=order,
        groups={**previous.groups, **definition.groups},
        plain_assignments=definition.plain_assignments or previous.plain_assignments,
    )


def _merge_builtins(base: ClassConfig, layer: ClassConfig) -> tuple[str, ...]:
    """Expand automatic matches in order of first appearance."""
    selected: list[str] = []
    for entry in (PRESET_ORDER,) if layer.builtin is None else layer.builtin:
        if entry == PRESET_ORDER:
            selected.extend(base.builtin or ())
        else:
            selected.append(entry)

    return tuple(dict.fromkeys(selected))


def _expand_order(
    order: tuple[str | NestedOrderConfig, ...] | None,
    inherited: tuple[str | NestedOrderConfig, ...],
) -> tuple[str | NestedOrderConfig, ...]:
    """Insert inherited entries at `...` unless the new order gives them a position."""
    if order is None:
        return inherited

    listed = set(names_in(order))
    remaining = tuple(entry for entry in inherited if entry_name(entry) not in listed)

    expanded: list[str | NestedOrderConfig] = []
    for entry in order:
        if entry == PRESET_ORDER:
            expanded.extend(remaining)
        else:
            expanded.append(entry)

    return tuple(expanded)


def _compile(config: Config) -> ResolvedConfig:
    return ResolvedConfig(config, compile_settings(config), msgspec.json.encode(config))


def _validate_overrides(config: Config, base: Config) -> None:
    """Check individual declarations even when no path selects them in this run."""
    variants = [base]
    scope = base
    for index, override in enumerate(config.file_overrides):
        variant = resolve(scope, (override,))
        variants.append(variant)

        try:
            compile_settings(variant)
        except ConfigValidationError as error:
            raise ConfigValidationError(key=f"overrides[{index}].{error.key}", reason=error.reason) from error

        # Earlier declarations can supply names. Only a matching path inherits their settings.
        scope = replace(
            base,
            module=replace(base.module, groups=variant.module.groups),
            class_=replace(base.class_, groups=variant.class_.groups, orders=variant.class_.orders),
        )

    validate_group_usage(config, resolved=variants)
