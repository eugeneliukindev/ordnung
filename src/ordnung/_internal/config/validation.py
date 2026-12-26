"""Validate group definitions, class selectors and references between configuration sections."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ordnung._internal.config.schema import (
    NAME_SLOT,
    PRESET_ORDER,
    REST,
    ClassConfig,
    OrderConfig,
    names_in,
)
from ordnung._internal.domain.groups import builtin_groups_by_name
from ordnung._internal.domain.order import ANY_PRIVATE, Sort
from ordnung._internal.ir.body import BodyKind
from ordnung._internal.layout import GroupConfig

if TYPE_CHECKING:
    from collections.abc import Sequence

    from ordnung._internal.config.schema import ClassOrderConfig, Config
    from ordnung._internal.layout import MatchConfig


_FIELD = "field"


class ConfigValidationError(Exception):
    """A configuration error with a dotted key relative to the project settings."""

    def __init__(self, *, key: str, reason: str) -> None:
        """Identify the invalid setting and explain why it was rejected."""
        super().__init__(f"{key}: {reason}")

        self.key = key
        self.reason = reason


def validate_group_usage(  # noqa: WPS210 - each body of each config
    config: Config,
    *,
    resolved: Sequence[Config],
) -> None:
    """Report a group that no project or file order can select."""
    listed = _listed_names(resolved)
    overrides = [
        (f"overrides[{index}].", override.module or OrderConfig(), override.class_ or ClassConfig())
        for index, override in enumerate(config.file_overrides)
    ]

    for under, module, class_ in (("", config.module, config.class_), *overrides):
        _validate_local_usage(under, class_, resolved)
        for body_kind, groups in ((BodyKind.MODULE, module.groups), (BodyKind.CLASS, class_.groups)):
            unused = next((name for name in groups if name not in listed[body_kind]), None)
            if unused is not None:
                raise ConfigValidationError(
                    key=f"{under}{body_kind}.groups.{unused}", reason=f"the group is in no order of a {body_kind}"
                )


def validate_groups(config: Config) -> None:
    """Validate user-defined module and class groups."""
    for body_kind, groups in ((BodyKind.MODULE, config.module.groups), (BodyKind.CLASS, config.class_.groups)):
        for name, group in groups.items():
            reason = _group_error(name, group, body_kind=body_kind)
            if reason is not None:
                raise ConfigValidationError(key=f"{body_kind}.groups.{name}", reason=reason)


def validate_match(key: str, match: MatchConfig) -> None:
    """Check that the selector uses module-level kinds."""
    for kind in match.kind:
        if kind not in builtin_groups_by_name(BodyKind.MODULE):
            raise ConfigValidationError(key=f"{key}.match", reason=f"no group of a module `{kind}`")


def validate_local_groups(key: str, definition: ClassOrderConfig) -> None:
    """Validate filters in the scope of one named order."""
    for name, group in definition.groups.items():
        reason = _group_error(name, group, body_kind=BodyKind.CLASS)
        if reason is not None:
            raise ConfigValidationError(key=f"{key}.groups.{name}", reason=reason)


def _validate_local_usage(prefix: str, classes: ClassConfig, resolved: Sequence[Config]) -> None:
    for name, definition in classes.orders.items():
        used = {
            entry
            for variant in resolved
            if (order := variant.class_.orders.get(name)) is not None
            for entry in names_in(order.order or ())
        }
        for key in definition.groups:
            if key not in used:
                raise ConfigValidationError(
                    key=f"{prefix}class.orders.{name}.groups.{key}", reason="the group is not used in this order"
                )


def _listed_names(resolved: Sequence[Config]) -> dict[BodyKind, set[str]]:
    """The names the orders of each body list, in any of the settings."""
    listed: dict[BodyKind, set[str]] = {BodyKind.MODULE: set(), BodyKind.CLASS: set()}

    for variant in resolved:
        class_orders = (
            variant.class_.order or (),
            *(definition.order or () for definition in variant.class_.orders.values()),
        )
        listed[BodyKind.MODULE].update(names_in(variant.module.order or ()))
        listed[BodyKind.CLASS].update(name for order in class_orders for name in names_in(order))

    return listed


def _group_error(name: str, group: GroupConfig, *, body_kind: BodyKind) -> str | None:
    """What is wrong with a group of the user of a module or of a class, if anything."""
    built_in = {*builtin_groups_by_name(BodyKind.MODULE), *builtin_groups_by_name(BodyKind.CLASS)}
    of_body = builtin_groups_by_name(body_kind)

    if (
        name in built_in
        or name in {REST, PRESET_ORDER, *(entry.name for entry in ANY_PRIVATE)}
        or name.startswith(NAME_SLOT)
    ):
        return "the name of a built-in group is taken"
    if group == GroupConfig(sort=group.sort):
        return "a group needs a filter: kind, name, visibility, decorator, base, metaclass, annotation, value or async"

    unknown = next((kind for kind in group.kind if kind not in of_body), None)
    if unknown is not None:
        return f"no built-in group `{unknown}` of a {body_kind} to filter by"

    if group.sort not in {None, Sort.SOURCE} and _FIELD in group.kind:
        return "fields keep their order: a group of them sorts by the source"
    return None
