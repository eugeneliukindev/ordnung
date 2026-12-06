"""The tables of a config turned into what the core orders a file by: presets laid over, filters into conditions.

The turning finds the mistakes the types of the tables cannot tell: how the groups and the orders fit together.
"""

from __future__ import annotations

import dataclasses
import enum
import functools
from typing import TYPE_CHECKING

import msgspec
import pathspec

from ordnung._internal.config.presets import builtin_order_of, preset_of
from ordnung._internal.config.schema import (
    NAME_SLOT,
    PRESET_ORDER,
    REST,
    ClassTable,
    GroupTable,
    ModuleTable,
    NestedOrderTable,
    PlainAssignments,
)
from ordnung._internal.core.settings import Settings
from ordnung._internal.domain.conditions import (
    Annotated,
    Anything,
    Assigned,
    DecoratedBy,
    Inherits,
    IsAsync,
    Named,
    Visible,
)
from ordnung._internal.domain.groups import CLASS_GROUPS, MODULE_GROUPS, BuiltinGroup, InGroup
from ordnung._internal.domain.order import (
    ANY_PRIVATE,
    AnyPrivate,
    ClassOrder,
    ClassOrders,
    Order,
    Rest,
    Sort,
    UserGroup,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from ordnung._internal.config.schema import ClassOrderTable, OverrideTable, SettingsTable
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.member import Visibility
    from ordnung._internal.domain.order import Place


_FIELD = "field"


class ConfigMistake(Exception):  # noqa: N818 - a mistake of the user, not an error of ordnung
    """A mistake of settings: the key, dotted from the top of the settings, and why it is one."""

    def __init__(self, *, key: str, reason: str) -> None:
        """Take the key of the mistake and the reason."""
        super().__init__(f"{key}: {reason}")

        self.key = key
        self.reason = reason


class _Scope(enum.StrEnum):
    """A body ordnung orders, in the words of the config and of its mistakes."""

    MODULE = "module"
    CLASS = "class"

    @property
    def builtin(self) -> Sequence[BuiltinGroup]:
        """The built-in groups of the scope."""
        return MODULE_GROUPS if self is _Scope.MODULE else CLASS_GROUPS


class SettingsBuilder:
    """The settings of the domain made of the tables of a config, and the mistakes the types of the tables cannot tell.

    A preset fills what the tables leave out; `"..."` in an order is the order of the preset written out in its place.
    """

    __slots__ = ("_written", "table")

    def __init__(self, written: SettingsTable) -> None:
        """Take the tables as the user writes them, or as overrides leave them."""
        self._written = written
        self.table = _resolved(written)

    def for_file(self, relative: str) -> SettingsBuilder:
        """The settings of a file, by its path from the config: each override whose patterns match it laid over."""
        applied = [
            override
            for override in self.table.overrides
            if pathspec.GitIgnoreSpec.from_lines(override.files).match_file(relative)
        ]

        # each override is checked as the config is read; groups only add up, so together they hold too
        return SettingsBuilder(functools.reduce(_laid_over, applied, self.table))

    def settings(self) -> Settings:
        """What the core orders a file by.

        Raises `ConfigMistake` for the first mistake: of a group, of an order, of the match of an order of some classes.
        """
        return _settings_of(self.table)

    def mistake(self) -> ConfigMistake | None:
        """The first mistake of the settings, of an override laid over them, or a group of the user in no order."""
        overridden = [
            (f"overrides[{index}].", _laid_over(self.table, override))
            for index, override in enumerate(self.table.overrides)
        ]
        for under, table in (("", self.table), *overridden):
            try:
                _settings_of(table)
            except ConfigMistake as mistake:
                return ConfigMistake(key=f"{under}{mistake.key}", reason=mistake.reason)

        return _unused_group(self._written)


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _OrderNames:
    """What the names of one `group-order` stand for, and the key its mistakes are told at."""

    key: str
    builtin: Mapping[str, BuiltinGroup]
    groups: Mapping[str, GroupTable]
    scope: _Scope

    def written_out(  # noqa: WPS231 - a case for each kind of entry, inside a nested order or not
        self,
        entries: Sequence[str | NestedOrderTable],
        *,
        nest: BuiltinGroup | None = None,
        sort: Sort | None = None,
    ) -> Iterator[tuple[str, Place, Sort | None]]:
        """Each place of the entries, with the name it is listed by and the sort a nested order sets for it.

        Raises `ConfigMistake` for a name of no group, or one nested where it is not below the group around it.
        """
        for entry in entries:
            if isinstance(entry, NestedOrderTable):
                inner = self.builtin.get(entry.group)
                if inner is None:
                    reason = f"no built-in group `{entry.group}` of a {self.scope} to nest"
                    raise ConfigMistake(key=self.key, reason=reason)

                self._check_below(entry.group, inner, nest=nest)
                yield from self.written_out(entry.group_order, nest=inner, sort=entry.sort or sort)
            elif entry == REST and nest is not None:
                yield nest.name, nest, sort
            else:
                place = self._place_of(entry, sort=sort)
                if place is None:
                    reason = (
                        f"no group `{entry}`: neither a built-in group of a {self.scope} nor one of {self.scope}.groups"
                    )
                    raise ConfigMistake(key=self.key, reason=reason)

                self._check_below(entry, place, nest=nest)
                yield entry, place, sort

    def _place_of(self, name: str, *, sort: Sort | None) -> Place | None:
        """The place a name stands for; `None` for a name of no group."""
        slot = name.removeprefix(NAME_SLOT)
        group = self.groups.get(name)

        if name == REST:
            return Rest()
        any_private = next((place for place in ANY_PRIVATE if place.name == name), None)
        if any_private is not None:
            return any_private
        if name.startswith(NAME_SLOT):
            return UserGroup(name=name, fits=Named(slot), sort=sort) if slot else None
        if group is not None:
            return UserGroup(name=name, fits=_group_filter(group, self.builtin), sort=group.sort or sort)
        return self.builtin.get(name)

    def _check_below(self, name: str, place: Place, *, nest: BuiltinGroup | None) -> None:
        """Raise `ConfigMistake` unless a place may stand in the nested order of `nest`, when there is one.

        Below a group stand the groups under it in the tree, a group of the user all of whose kinds are under it or
        are it, and `name:<name>`; not `private` or `mangled`, which take members of every group.
        """
        if nest is None:
            return

        match place:
            case BuiltinGroup():
                fits = _below(place.parent, nest)
            case UserGroup(name=group_name) if group_name in self.groups:
                below = [self.builtin.get(name) for name in self.groups[group_name].kind]
                fits = bool(below) and all(_below(group, nest) for group in below)
            case AnyPrivate():
                fits = False
            case _:
                fits = True

        if not fits:
            raise ConfigMistake(key=self.key, reason=f"`{name}` is not below `{nest.name}`")


def _resolved(table: SettingsTable) -> SettingsTable:
    """The settings with what their preset and built-in orders of classes bring, where the user sets nothing.

    An order left out is that of the preset, and `"..."` in an order is the order of the preset written out in its
    place. The groups add up: those of the preset, of each built-in order of classes, then of the user, each replacing
    one of the same name. Settings resolved once come out of it the same.
    """
    preset = preset_of(table.preset)

    class_groups = dict(preset.class_.groups)
    for name in table.class_.builtin:
        class_groups.update(builtin_order_of(name).groups)

    module_order = preset.module.group_order or ()
    class_order = preset.class_.group_order or ()
    module_table = msgspec.structs.replace(
        table.module,
        group_order=_written_out(table.module.group_order, preset=module_order),
        groups={**(preset.module.groups), **table.module.groups},
    )
    class_table = msgspec.structs.replace(
        table.class_,
        group_order=_written_out(table.class_.group_order, preset=class_order),
        groups={**class_groups, **table.class_.groups},
        overrides=tuple(
            msgspec.structs.replace(override, group_order=_written_out(override.group_order, preset=class_order))
            for override in table.class_.overrides
        ),
    )

    return msgspec.structs.replace(table, module=module_table, class_=class_table)


def _settings_of(table: SettingsTable) -> Settings:
    """What the core orders a file by, of its settings, resolved first if they are not.

    Raises `ConfigMistake` for the first mistake of the settings: of a group, of an order, of the match of an order of
    some classes.
    """
    table = _resolved(table)
    class_groups = table.class_.groups
    _refuse_group_mistakes(table)

    default = ClassOrder(
        name=None,
        order=_order_of("class.group-order", table.class_.group_order or (), _Scope.CLASS, class_groups, table.sort),
        assignments_are_fields=False,
    )
    own = [
        _class_order_of(f"class.overrides[{index}]", order, class_groups, table.sort)
        for index, order in enumerate(table.class_.overrides)
    ]
    builtin = [
        _class_order_of(f"class.builtin.{name}", builtin_order_of(name).order, class_groups, table.sort)
        for name in table.class_.builtin
    ]

    return Settings(
        module_order=_order_of(
            "module.group-order", table.module.group_order or (), _Scope.MODULE, table.module.groups, table.sort
        ),
        class_orders=ClassOrders([*own, *builtin], default=default),
        section_comments=table.section_comments,
        safe_decorators=(*table.safe_decorators, *table.extend_safe_decorators),
        target_version=table.target_version,
    )


def _unused_group(table: SettingsTable) -> ConfigMistake | None:  # noqa: WPS210 - each scope of each table
    """The first group of the user, of the config or of an override, that no order of its scope lists.

    Takes the settings as the user writes them, not resolved: the groups of the preset need no order.
    """
    listed = _listed_names(table)
    overrides = [
        (f"overrides[{index}].", override.module or ModuleTable(), override.class_ or ClassTable())
        for index, override in enumerate(table.overrides)
    ]

    for under, module, class_ in (("", table.module, table.class_), *overrides):
        for scope, groups in ((_Scope.MODULE, module.groups), (_Scope.CLASS, class_.groups)):
            unused = next((name for name in groups if name not in listed[scope]), None)
            if unused is not None:
                return ConfigMistake(
                    key=f"{under}{scope}.groups.{unused}", reason=f"the group is in no order of a {scope}"
                )

    return None


def _names_in(order: Sequence[str | NestedOrderTable]) -> Iterator[str]:
    """Each name an order lists, those of its nested orders among them."""
    for entry in order:
        if isinstance(entry, NestedOrderTable):
            yield entry.group
            yield from _names_in(entry.group_order)
        else:
            yield entry


def _filter_of(  # noqa: PLR0913, WPS211 - a parameter for each filter of the config
    *,
    builtin: Mapping[str, BuiltinGroup],
    kind: tuple[str, ...] = (),
    name: tuple[str, ...] = (),
    visibility: tuple[Visibility, ...] = (),
    decorator: tuple[str, ...] = (),
    base: tuple[str, ...] = (),
    annotation: tuple[str, ...] = (),
    value: tuple[str, ...] = (),
    is_async: bool | None = None,
) -> Condition:
    """The condition of the filters set, all of them; with none set, every member fits.

    The names of `kind` are looked up in `builtin`, and fit nothing when none of them is there.
    """
    globs = ((name, Named), (decorator, DecoratedBy), (base, Inherits), (annotation, Annotated), (value, Assigned))
    filters: list[Condition] = [make(*patterns) for patterns, make in globs if patterns]

    if kind:
        filters.append(InGroup(*(builtin[each] for each in kind if each in builtin)))
    if visibility:
        filters.append(Visible(*visibility))
    if is_async is not None:
        filters.append(IsAsync() if is_async else ~IsAsync())

    if not filters:
        return Anything()
    return functools.reduce(lambda left, right: left & right, filters)


def _order_of(
    key: str,
    entries: Sequence[str | NestedOrderTable],
    scope: _Scope,
    groups: Mapping[str, GroupTable],
    sort: Sort,
) -> Order:
    """The order of a `group-order`, its nested orders written out in their places, each group sorted by `sort`.

    Raises `ConfigMistake` at `key` for a name of no group, a group nested where it is not below the group around it,
    or a group listed twice.
    """
    places: list[Place] = []
    sorts: dict[BuiltinGroup, Sort] = {}
    listed: list[str] = []

    names = _OrderNames(
        key=key,
        builtin={group.name: group for group in scope.builtin},
        groups=groups,
        scope=scope,
    )

    for name, place, place_sort in names.written_out(entries):
        if name in listed:
            raise ConfigMistake(key=key, reason=f"`{name}` is listed twice")
        listed.append(name)
        places.append(place)
        if isinstance(place, BuiltinGroup) and place_sort is not None:
            sorts[place] = place_sort

    return Order(places, builtin=scope.builtin, sort=sort, sorts=sorts)


def _below(group: BuiltinGroup | None, nest: BuiltinGroup) -> bool:
    """Whether a group is `nest` or below it in the tree."""
    while group is not None and group is not nest:
        group = group.parent
    return group is nest


def _refuse_group_mistakes(table: SettingsTable) -> None:
    """Raise `ConfigMistake` for the first group of the user that is wrong, of a module or of a class."""
    for scope, groups in ((_Scope.MODULE, table.module.groups), (_Scope.CLASS, table.class_.groups)):
        for name, group in groups.items():
            reason = _group_mistake(name, group, scope=scope)
            if reason is not None:
                raise ConfigMistake(key=f"{scope}.groups.{name}", reason=reason)


def _listed_names(table: SettingsTable) -> dict[_Scope, set[str]]:
    """The names the orders of each scope list, in the settings and in each override laid over them."""
    base = _resolved(table)
    listed: dict[_Scope, set[str]] = {_Scope.MODULE: set(), _Scope.CLASS: set()}

    for variant in (base, *(_resolved(_laid_over(base, override)) for override in table.overrides)):
        class_orders = (
            variant.class_.group_order or (),
            *(override.group_order for override in variant.class_.overrides),
            *(builtin_order_of(name).order.group_order for name in variant.class_.builtin),
        )
        listed[_Scope.MODULE].update(_names_in(variant.module.group_order or ()))
        listed[_Scope.CLASS].update(name for order in class_orders for name in _names_in(order))

    return listed


def _class_order_of(
    key: str,
    class_order: ClassOrderTable,
    groups: Mapping[str, GroupTable],
    sort: Sort,
) -> tuple[Condition, ClassOrder]:
    """An order of some classes, at `key` of the settings, with the condition of the classes it orders.

    Raises `ConfigMistake` for a group of its match or of its order that there is not.
    """
    module_builtin = {group.name: group for group in MODULE_GROUPS}
    unknown = next((kind for kind in class_order.match.kind if kind not in module_builtin), None)
    if unknown is not None:
        raise ConfigMistake(key=f"{key}.match", reason=f"no group of a module `{unknown}`")

    fits = _filter_of(
        builtin=module_builtin,
        kind=class_order.match.kind,
        name=class_order.match.name,
        base=class_order.match.base,
        decorator=class_order.match.decorator,
    )

    return fits, ClassOrder(
        name=class_order.name or key.removeprefix("class.builtin."),
        order=_order_of(
            f"{key}.group-order",
            class_order.group_order,
            _Scope.CLASS,
            groups,
            sort,
        ),
        assignments_are_fields=class_order.plain_assignments is PlainAssignments.FIELD,
    )


def _written_out(
    order: tuple[str | NestedOrderTable, ...] | None,
    *,
    preset: tuple[str | NestedOrderTable, ...],
) -> tuple[str | NestedOrderTable, ...]:
    """An order with `"..."` written out as the order of the preset; the order of the preset when there is none.

    `"..."` brings the places of the preset the order does not list itself: a group listed stands where it is listed.
    """
    if order is None:
        return preset

    listed = set(_names_in(order))
    # the first name of a place is its own: a nested order is named by its group
    rest_of_preset = [place for place in preset if next(_names_in((place,))) not in listed]

    written: list[str | NestedOrderTable] = []
    for place in order:
        if place == PRESET_ORDER:
            written += rest_of_preset
        else:
            written.append(place)
    return tuple(written)


def _group_mistake(name: str, group: GroupTable, *, scope: _Scope) -> str | None:
    """What is wrong with a group of the user of a scope, if anything."""
    built_in = {builtin_group.name for builtin_group in (*MODULE_GROUPS, *CLASS_GROUPS)}
    of_scope = {builtin_group.name for builtin_group in scope.builtin}

    if (
        name in built_in
        or name in {REST, PRESET_ORDER, *(place.name for place in ANY_PRIVATE)}
        or name.startswith(NAME_SLOT)
    ):
        return "the name of a built-in group is taken"
    if group == GroupTable(sort=group.sort):
        return "a group needs a filter: kind, name, visibility, decorator, base, annotation, value or async"

    unknown = next((kind for kind in group.kind if kind not in of_scope), None)
    if unknown is not None:
        return f"no built-in group `{unknown}` of a {scope} to filter by"

    if group.sort not in {None, Sort.SOURCE} and _FIELD in group.kind:
        return "fields keep their order: a group of them sorts by the source"
    return None


def _group_filter(group: GroupTable, builtin: Mapping[str, BuiltinGroup]) -> Condition:
    return _filter_of(
        builtin=builtin,
        kind=group.kind,
        name=group.name,
        visibility=group.visibility,
        decorator=group.decorator,
        base=group.base,
        annotation=group.annotation,
        value=group.value,
        is_async=group.is_async,
    )


def _laid_over(table: SettingsTable, override: OverrideTable) -> SettingsTable:
    """The settings with what an override sets in place of theirs.

    Each key set replaces the one of the settings, but the groups of `module` and of `class`, which add to theirs.
    """
    changes = {
        field: value
        for field in override.__struct_fields__
        if field not in {"files", "module", "class_"} and (value := getattr(override, field)) is not None
    }

    # the groups add to those of the config, as those of the config to those of the preset
    if override.module is not None:
        changes["module"] = msgspec.structs.replace(
            table.module,
            group_order=override.module.group_order or table.module.group_order,
            groups={**table.module.groups, **override.module.groups},
        )

    if override.class_ is not None:
        changes["class_"] = msgspec.structs.replace(
            table.class_,
            group_order=override.class_.group_order or table.class_.group_order,
            groups={**table.class_.groups, **override.class_.groups},
            builtin=override.class_.builtin or table.class_.builtin,
            overrides=override.class_.overrides or table.class_.overrides,
        )

    return msgspec.structs.replace(table, **changes)
