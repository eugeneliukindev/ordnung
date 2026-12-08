"""The tables of a config turned into what a file is reordered by: presets laid over, filters into conditions.

The turning finds the mistakes the types of the tables cannot tell: how the groups and the orders fit together.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from typing import TYPE_CHECKING

import msgspec
import pathspec

from ordnung._internal.config.presets import BUILTIN_ORDERS, PRESETS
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
from ordnung._internal.domain.body import BodyKind
from ordnung._internal.domain.conditions import (
    Annotated,
    Anything,
    Assigned,
    DecoratedBy,
    DecoratedOutside,
    Inherits,
    IsAsync,
    Metaclass,
    Named,
    Visible,
)
from ordnung._internal.domain.groups import BuiltinGroup, InGroup, builtin_groups, builtin_groups_by_name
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
from ordnung._internal.reorder import Settings

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from ordnung._internal.config.schema import ClassOrderTable, FileOverrideTable, SettingsTable
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import Entry


_FIELD = "field"


class ConfigMistake(Exception):  # noqa: N818 - a mistake of the user, not an error of ordnung
    """A mistake of settings: the key, dotted from the top of the settings, and why it is one."""

    def __init__(self, *, key: str, reason: str) -> None:
        """Take the key of the mistake and the reason."""
        super().__init__(f"{key}: {reason}")

        self.key = key
        self.reason = reason


class FileSettings:
    """The settings of a file as the tables of its config set them, and the mistakes their types cannot tell.

    A preset fills what the tables leave out; `"..."` in an order is the order of the preset written out in its place.
    """

    __slots__ = ("_built", "_for_file", "_override_specs", "_written", "table")

    def __init__(self, written: SettingsTable) -> None:
        """Take the tables as the user writes them, or as overrides leave them."""
        self._written = written
        self.table = _with_presets(written)
        self._override_specs = [
            pathspec.GitIgnoreSpec.from_lines(override.files) for override in self.table.file_overrides
        ]
        # the files of a project share a few sets of overrides: each set is laid over and built once
        self._for_file: dict[tuple[int, ...], FileSettings] = {}
        self._built: Settings | None = None

    @property
    def encoded(self) -> bytes:
        """The settings as bytes: the same for the same settings."""
        return msgspec.json.encode(self.table)

    def for_file(self, relative: str) -> FileSettings:
        """The settings of a file, by its path from the config: each override whose patterns match it laid over."""
        applied = tuple(index for index, spec in enumerate(self._override_specs) if spec.match_file(relative))
        if applied not in self._for_file:
            overrides = [self.table.file_overrides[index] for index in applied]
            # each override is checked as the config is read; groups only add up, so together they hold too
            self._for_file[applied] = FileSettings(reduce(_with_override, overrides, self.table))
        return self._for_file[applied]

    def build(self) -> Settings:
        """What a file is reordered by.

        Raises `ConfigMistake` for the first mistake: of a group, of an order, of the match of an order of some classes.
        """
        if self._built is None:
            self._built = _build_settings(self.table)
        return self._built

    def mistake(self) -> ConfigMistake | None:
        """The first mistake of the settings, of an override laid over them, or a group of the user in no order."""
        variants = [
            ("", self),
            *(
                (f"overrides[{index}].", FileSettings(_with_override(self.table, override)))
                for index, override in enumerate(self.table.file_overrides)
            ),
        ]
        for under, settings in variants:
            try:
                settings.build()
            except ConfigMistake as mistake:
                return ConfigMistake(key=f"{under}{mistake.key}", reason=mistake.reason)

        return _unused_group_mistake(self._written, resolved=[variant.table for _, variant in variants])


@dataclass(frozen=True, slots=True, kw_only=True)
class _OrderNames:
    """What the names of one `group-order` stand for, and the key its mistakes are told at."""

    key: str
    builtin: Mapping[str, BuiltinGroup]
    groups: Mapping[str, GroupTable]
    body_kind: BodyKind

    def resolve_entries(  # noqa: WPS231 - a case for each kind of written entry, inside a nested order or not
        self,
        written_entries: Sequence[str | NestedOrderTable],
        *,
        nest: BuiltinGroup | None = None,
        sort: Sort | None = None,
    ) -> Iterator[tuple[str, Entry, Sort | None]]:
        """Each entry of the written entries, with the name it is listed by and the sort a nested order sets for it.

        Raises `ConfigMistake` for a name of no group, or one nested where it is not below the group around it.
        """
        for written_entry in written_entries:
            if isinstance(written_entry, NestedOrderTable):
                inner = self.builtin.get(written_entry.group)
                if inner is None:
                    reason = f"no built-in group `{written_entry.group}` of a {self.body_kind} to nest"
                    raise ConfigMistake(key=self.key, reason=reason)

                self._check_below(written_entry.group, inner, nest=nest)
                yield from self.resolve_entries(written_entry.group_order, nest=inner, sort=written_entry.sort or sort)
            elif written_entry == REST and nest is not None:
                yield nest.name, nest, sort
            else:
                entry = self._resolve_entry(written_entry, sort=sort)
                if entry is None:
                    reason = f"no group `{written_entry}`: neither a built-in group of a {self.body_kind} nor one of {self.body_kind}.groups"
                    raise ConfigMistake(key=self.key, reason=reason)

                self._check_below(written_entry, entry, nest=nest)
                yield written_entry, entry, sort

    def _resolve_entry(self, name: str, *, sort: Sort | None) -> Entry | None:
        """The entry a name stands for; `None` for a name of no group."""
        slot = name.removeprefix(NAME_SLOT)
        group = self.groups.get(name)

        if name == REST:
            return Rest()
        any_private = next((entry for entry in ANY_PRIVATE if entry.name == name), None)
        if any_private is not None:
            return any_private
        if name.startswith(NAME_SLOT):
            return UserGroup(name=name, condition=Named(slot), sort=sort) if slot else None
        if group is not None:
            return UserGroup(name=name, condition=_build_filter(group, self.builtin), sort=group.sort or sort)
        return self.builtin.get(name)

    def _check_below(self, name: str, entry: Entry, *, nest: BuiltinGroup | None) -> None:
        """Raise `ConfigMistake` unless an entry may stand in the nested order of `nest`, when there is one.

        Below a group stand the groups under it in the tree, a group of the user all of whose kinds are under it or
        are it, and `name:<name>`; not `private` or `mangled`, which take members of every group.
        """
        if nest is None:
            return

        match entry:
            case BuiltinGroup():
                is_below = _below(entry.parent, nest)
            case UserGroup(name=group_name) if group_name in self.groups:
                below = [self.builtin.get(name) for name in self.groups[group_name].kind]
                is_below = bool(below) and all(_below(group, nest) for group in below)
            case AnyPrivate():
                is_below = False
            case _:
                is_below = True

        if not is_below:
            raise ConfigMistake(key=self.key, reason=f"`{name}` is not below `{nest.name}`")


def _with_presets(table: SettingsTable) -> SettingsTable:
    """The settings with what their preset and built-in orders of classes bring, where the user sets nothing.

    An order left out is that of the preset, and `"..."` in an order is the order of the preset written out in its
    place. The groups add up: those of the preset, of each built-in order of classes, then of the user, each replacing
    one of the same name. Settings resolved once come out of it the same.
    """
    preset = PRESETS[table.preset]

    class_groups = dict(preset.class_.groups)
    for name in table.class_.builtin:
        class_groups.update(BUILTIN_ORDERS[name].groups)

    module_order = preset.module.group_order or ()
    class_order = preset.class_.group_order or ()
    module_table = msgspec.structs.replace(
        table.module,
        group_order=_with_preset_order(table.module.group_order, preset=module_order),
        groups={**(preset.module.groups), **table.module.groups},
    )
    class_table = msgspec.structs.replace(
        table.class_,
        group_order=_with_preset_order(table.class_.group_order, preset=class_order),
        groups={**class_groups, **table.class_.groups},
        class_orders=tuple(
            msgspec.structs.replace(
                class_order_table, group_order=_with_preset_order(class_order_table.group_order, preset=class_order)
            )
            for class_order_table in table.class_.class_orders
        ),
    )

    return msgspec.structs.replace(table, module=module_table, class_=class_table)


def _build_settings(table: SettingsTable) -> Settings:
    """What a file is reordered by, of its settings resolved.

    Raises `ConfigMistake` for the first mistake of the settings: of a group, of an order, of the match of an order of
    some classes.
    """
    class_groups = table.class_.groups
    _check_groups(table)

    default = ClassOrder(
        name=None,
        match=Anything(),
        order=_build_order(
            "class.group-order",
            table.class_.group_order or (),
            body_kind=BodyKind.CLASS,
            groups=class_groups,
            sort=table.sort,
        ),
        assignments_are_fields=False,
    )
    own = [
        _build_class_order(f"class.overrides[{index}]", order, groups=class_groups, sort=table.sort)
        for index, order in enumerate(table.class_.class_orders)
    ]
    builtin = [
        _build_class_order(f"class.builtin.{name}", BUILTIN_ORDERS[name].order, groups=class_groups, sort=table.sort)
        for name in table.class_.builtin
    ]

    return Settings(
        module_order=_build_order(
            "module.group-order",
            table.module.group_order or (),
            body_kind=BodyKind.MODULE,
            groups=table.module.groups,
            sort=table.sort,
        ),
        class_orders=ClassOrders(orders=(*own, *builtin), default=default),
        section_comments=table.section_comments,
        registers=DecoratedOutside(*table.safe_decorators, *table.extend_safe_decorators),
        registering_bases=Inherits(*table.registering_bases, *table.extend_registering_bases),
        target_version=table.target_version,
    )


def _unused_group_mistake(  # noqa: WPS210 - each body of each table
    table: SettingsTable,
    *,
    resolved: Sequence[SettingsTable],
) -> ConfigMistake | None:
    """The first group of the user, of the config or of an override, that no order of its body lists.

    Takes the settings as the user writes them, not resolved: the groups of the preset need no order. The orders are
    those of `resolved`: the settings, and each override laid over them.
    """
    listed = _listed_names(resolved)
    overrides = [
        (f"overrides[{index}].", override.module or ModuleTable(), override.class_ or ClassTable())
        for index, override in enumerate(table.file_overrides)
    ]

    for under, module, class_ in (("", table.module, table.class_), *overrides):
        for body_kind, groups in ((BodyKind.MODULE, module.groups), (BodyKind.CLASS, class_.groups)):
            unused = next((name for name in groups if name not in listed[body_kind]), None)
            if unused is not None:
                return ConfigMistake(
                    key=f"{under}{body_kind}.groups.{unused}", reason=f"the group is in no order of a {body_kind}"
                )

    return None


def _names_in(order: Sequence[str | NestedOrderTable]) -> Iterator[str]:
    """Each name an order lists, those of its nested orders among them."""
    for written_entry in order:
        if isinstance(written_entry, NestedOrderTable):
            yield written_entry.group
            yield from _names_in(written_entry.group_order)
        else:
            yield written_entry


def _build_filter(group: GroupTable, builtin: Mapping[str, BuiltinGroup]) -> Condition:
    """The condition of the filters a group sets, all of them; with none set, every member matches.

    The names of `kind` are looked up in `builtin`, and match nothing when none of them is there.
    """
    globs = (
        (group.name, Named),
        (group.decorator, DecoratedBy),
        (group.base, Inherits),
        (group.metaclass, Metaclass),
        (group.annotation, Annotated),
        (group.value, Assigned),
    )
    filters: list[Condition] = [make(*patterns) for patterns, make in globs if patterns]

    if group.kind:
        filters.append(InGroup(*(builtin[kind] for kind in group.kind if kind in builtin)))
    if group.visibility:
        filters.append(Visible(*group.visibility))
    if group.is_async is not None:
        filters.append(IsAsync() if group.is_async else ~IsAsync())

    if not filters:
        return Anything()
    return reduce(lambda left, right: left & right, filters)


def _build_order(
    key: str,
    written_entries: Sequence[str | NestedOrderTable],
    *,
    body_kind: BodyKind,
    groups: Mapping[str, GroupTable],
    sort: Sort,
) -> Order:
    """The order of a `group-order`, its nested orders written out in their places, each group sorted by `sort`.

    Raises `ConfigMistake` at `key` for a name of no group, a group nested where it is not below the group around it,
    or a group listed twice.
    """
    entries: list[Entry] = []
    sorts: dict[BuiltinGroup, Sort] = {}
    listed: list[str] = []

    names = _OrderNames(
        key=key,
        builtin=builtin_groups_by_name(body_kind),
        groups=groups,
        body_kind=body_kind,
    )

    for name, entry, entry_sort in names.resolve_entries(written_entries):
        if name in listed:
            raise ConfigMistake(key=key, reason=f"`{name}` is listed twice")
        listed.append(name)
        entries.append(entry)
        if isinstance(entry, BuiltinGroup) and entry_sort is not None:
            sorts[entry] = entry_sort

    return Order(entries, builtin=builtin_groups(body_kind), sort=sort, sorts=sorts)


def _below(group: BuiltinGroup | None, nest: BuiltinGroup) -> bool:
    """Whether a group is `nest` or below it in the tree."""
    while group is not None and group is not nest:
        group = group.parent
    return group is nest


def _check_groups(table: SettingsTable) -> None:
    """Raise `ConfigMistake` for the first group of the user that is wrong, of a module or of a class."""
    for body_kind, groups in ((BodyKind.MODULE, table.module.groups), (BodyKind.CLASS, table.class_.groups)):
        for name, group in groups.items():
            reason = _group_mistake(name, group, body_kind=body_kind)
            if reason is not None:
                raise ConfigMistake(key=f"{body_kind}.groups.{name}", reason=reason)


def _listed_names(resolved: Sequence[SettingsTable]) -> dict[BodyKind, set[str]]:
    """The names the orders of each body list, in any of the settings."""
    listed: dict[BodyKind, set[str]] = {BodyKind.MODULE: set(), BodyKind.CLASS: set()}

    for variant in resolved:
        class_orders = (
            variant.class_.group_order or (),
            *(override.group_order for override in variant.class_.class_orders),
            *(BUILTIN_ORDERS[name].order.group_order for name in variant.class_.builtin),
        )
        listed[BodyKind.MODULE].update(_names_in(variant.module.group_order or ()))
        listed[BodyKind.CLASS].update(name for order in class_orders for name in _names_in(order))

    return listed


def _build_class_order(
    key: str,
    class_order: ClassOrderTable,
    *,
    groups: Mapping[str, GroupTable],
    sort: Sort,
) -> ClassOrder:
    """A class order, at `key` of the settings, with the condition of the classes it orders.

    Raises `ConfigMistake` for a group of its match or of its order that there is not.
    """
    module_builtin = builtin_groups_by_name(BodyKind.MODULE)
    unknown = next((kind for kind in class_order.match.kind if kind not in module_builtin), None)
    if unknown is not None:
        raise ConfigMistake(key=f"{key}.match", reason=f"no group of a module `{unknown}`")

    match = class_order.match
    return ClassOrder(
        name=class_order.name or key.removeprefix("class.builtin."),
        match=_build_filter(
            GroupTable(
                kind=match.kind, name=match.name, base=match.base, decorator=match.decorator, metaclass=match.metaclass
            ),
            module_builtin,
        ),
        order=_build_order(
            f"{key}.group-order",
            class_order.group_order,
            body_kind=BodyKind.CLASS,
            groups=groups,
            sort=sort,
        ),
        assignments_are_fields=class_order.plain_assignments is PlainAssignments.FIELD,
    )


def _with_preset_order(
    order: tuple[str | NestedOrderTable, ...] | None,
    *,
    preset: tuple[str | NestedOrderTable, ...],
) -> tuple[str | NestedOrderTable, ...]:
    """An order with `"..."` written out as the order of the preset; the order of the preset when there is none.

    `"..."` brings the entries of the preset the order does not list itself: a group listed stands where it is listed.
    """
    if order is None:
        return preset

    listed = set(_names_in(order))
    # the first name of an entry is its own: a nested order is named by its group
    rest_of_preset = [written_entry for written_entry in preset if next(_names_in((written_entry,))) not in listed]

    written: list[str | NestedOrderTable] = []
    for written_entry in order:
        if written_entry == PRESET_ORDER:
            written += rest_of_preset
        else:
            written.append(written_entry)
    return tuple(written)


def _group_mistake(name: str, group: GroupTable, *, body_kind: BodyKind) -> str | None:
    """What is wrong with a group of the user of a module or of a class, if anything."""
    built_in = {*builtin_groups_by_name(BodyKind.MODULE), *builtin_groups_by_name(BodyKind.CLASS)}
    of_body = builtin_groups_by_name(body_kind)

    if (
        name in built_in
        or name in {REST, PRESET_ORDER, *(entry.name for entry in ANY_PRIVATE)}
        or name.startswith(NAME_SLOT)
    ):
        return "the name of a built-in group is taken"
    if group == GroupTable(sort=group.sort):
        return "a group needs a filter: kind, name, visibility, decorator, base, metaclass, annotation, value or async"

    unknown = next((kind for kind in group.kind if kind not in of_body), None)
    if unknown is not None:
        return f"no built-in group `{unknown}` of a {body_kind} to filter by"

    if group.sort not in {None, Sort.SOURCE} and _FIELD in group.kind:
        return "fields keep their order: a group of them sorts by the source"
    return None


def _with_override(table: SettingsTable, override: FileOverrideTable) -> SettingsTable:
    """The settings with what an override sets in place of theirs.

    Each key set replaces the one of the settings, but the groups of `module` and of `class`, which add to theirs.
    """
    changes = {
        field: value
        for field in override.__struct_fields__
        if field not in {"files", "module", "class_"} and (value := getattr(override, field)) is not None
    }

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
            class_orders=override.class_.class_orders or table.class_.class_orders,
        )

    return msgspec.structs.replace(table, **changes)
