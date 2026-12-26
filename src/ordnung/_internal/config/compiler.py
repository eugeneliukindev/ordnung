"""Compile resolved configuration into the rules used by the ordering engine."""

from __future__ import annotations

import dataclasses
from functools import reduce
from typing import TYPE_CHECKING

from ordnung._internal.config.schema import (
    NAME_SLOT,
    REST,
    ClassConfig,
    ClassOrderConfig,
    NestedOrderConfig,
)
from ordnung._internal.config.validation import (
    ConfigValidationError,
    validate_groups,
    validate_local_groups,
    validate_match,
)
from ordnung._internal.domain.conditions import (
    ANYTHING,
    IS_ASYNC,
    Annotated,
    Assigned,
    DecoratedBy,
    DecoratedOutside,
    Inherits,
    Metaclass,
    Named,
    Visible,
)
from ordnung._internal.domain.groups import BuiltinGroup, InGroup, builtin_groups, builtin_groups_by_name
from ordnung._internal.domain.order import (
    ANY_PRIVATE,
    AnyPrivate,
    ClassOrder,
    ClassOrderSelector,
    Order,
    Rest,
    Sort,
    UserGroup,
)
from ordnung._internal.domain.planner import Planner
from ordnung._internal.integrations import BUILTIN_ORDERS
from ordnung._internal.ir.body import BodyKind
from ordnung._internal.layout import GroupConfig
from ordnung._internal.reorder import Settings

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

    from ordnung._internal.config.schema import Config
    from ordnung._internal.domain.conditions import Condition
    from ordnung._internal.domain.order import Entry
    from ordnung._internal.integrations.base import Integration
    from ordnung._internal.layout import MatchConfig


def compile_settings(config: Config) -> Settings:
    """Compile a resolved configuration and reject invalid orders before processing source."""
    class_groups = config.class_.groups
    validate_groups(config)

    default = ClassOrder(
        name=None,
        match=ANYTHING,
        order=_build_order(
            "class.order",
            config.class_.order or (),
            body_kind=BodyKind.CLASS,
            groups=class_groups,
            sort=config.sort,
        ),
        plain_assignments=None,
    )
    planner = Planner(
        module_order=_build_order(
            "module.order",
            config.module.order or (),
            body_kind=BodyKind.MODULE,
            groups=config.module.groups,
            sort=config.sort,
        ),
        class_orders=ClassOrderSelector(
            orders=tuple(_class_orders(config)),
            default=default,
            models=tuple(
                (_class_match(definition.match), definition.semantics)
                for definition in BUILTIN_ORDERS.values()
                if definition.semantics is not None and definition.recognize_model
            ),
        ),
        registers=DecoratedOutside(*config.safe_decorators, *config.extend_safe_decorators),
        registering_bases=Inherits(*config.registering_bases, *config.extend_registering_bases),
    )
    return Settings(
        planner=planner,
        section_comments=config.section_comments,
        target_version=config.target_version,
    )


@dataclasses.dataclass(frozen=True, slots=True, kw_only=True)
class _OrderNames:
    """Resolve group names within one order and attach its key to validation errors."""

    key: str
    builtin: Mapping[str, BuiltinGroup]
    groups: Mapping[str, GroupConfig]
    body_kind: BodyKind

    def resolve_entries(  # noqa: WPS231 - a case for each kind of written entry, inside a nested order or not
        self,
        written_entries: Sequence[str | NestedOrderConfig],
        *,
        nest: BuiltinGroup | None = None,
        sort: Sort | None = None,
    ) -> Iterator[tuple[str, Entry, Sort | None]]:
        """Each entry of the written entries, with the name it is listed by and the sort a nested order sets for it.

        Raises `ConfigValidationError` for a name of no group, or one nested where it is not below the group around it.
        """
        for written_entry in written_entries:
            if isinstance(written_entry, NestedOrderConfig):
                inner = self.builtin.get(written_entry.group)
                if inner is None:
                    reason = f"no built-in group `{written_entry.group}` of a {self.body_kind} to nest"
                    raise ConfigValidationError(key=self.key, reason=reason)

                self._check_below(written_entry.group, inner, nest=nest)
                yield from self.resolve_entries(written_entry.order, nest=inner, sort=written_entry.sort or sort)
            elif written_entry == REST and nest is not None:
                yield nest.name, nest, sort
            else:
                entry = self._resolve_entry(written_entry, sort=sort)
                if entry is None:
                    reason = f"no group `{written_entry}`: neither a built-in group of a {self.body_kind} nor one of {self.body_kind}.groups"
                    raise ConfigValidationError(key=self.key, reason=reason)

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
        """Raise `ConfigValidationError` unless an entry may stand in the nested order of `nest`, when there is one.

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
            raise ConfigValidationError(key=self.key, reason=f"`{name}` is not below `{nest.name}`")


def _build_filter(group: GroupConfig, builtin: Mapping[str, BuiltinGroup]) -> Condition:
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
        filters.append(IS_ASYNC if group.is_async else ~IS_ASYNC)

    if not filters:
        return ANYTHING
    return reduce(lambda left, right: left & right, filters)


def _build_order(
    key: str,
    written_entries: Sequence[str | NestedOrderConfig],
    *,
    body_kind: BodyKind,
    groups: Mapping[str, GroupConfig],
    sort: Sort,
) -> Order:
    """Flatten nested entries and reject duplicate groups or invalid nesting."""
    entries: list[Entry] = []
    sorts: dict[BuiltinGroup, Sort] = {}
    listed: set[str] = set()

    names = _OrderNames(
        key=key,
        builtin=builtin_groups_by_name(body_kind),
        groups=groups,
        body_kind=body_kind,
    )

    for name, entry, entry_sort in names.resolve_entries(written_entries):
        if name in listed:
            raise ConfigValidationError(key=key, reason=f"`{name}` is listed twice")
        listed.add(name)
        entries.append(entry)
        if isinstance(entry, BuiltinGroup) and entry_sort is not None:
            sorts[entry] = entry_sort

    return Order(entries, builtin=builtin_groups(body_kind), sort=sort, sorts=sorts)


def _below(group: BuiltinGroup | None, nest: BuiltinGroup) -> bool:
    """Whether a group is `nest` or below it in the tree."""
    while group is not None and group is not nest:
        group = group.parent
    return group is nest


def _matches(classes: ClassConfig) -> Iterator[tuple[str, MatchConfig, bool]]:
    """Bind explicit rules first, then the automatic matches of enabled integrations."""
    for index, rule in enumerate(classes.rules or ()):
        key = f"class.rules[{index}]"
        if rule.use not in classes.orders and rule.use not in BUILTIN_ORDERS:
            raise ConfigValidationError(key=f"{key}.use", reason=f"unknown class order `{rule.use}`")
        validate_match(key, rule.match)
        yield rule.use, rule.match, False

    for name, match in _automatic_matches(classes.builtin or ()):
        yield name, match, True


def _automatic_matches(names: Sequence[str]) -> Iterator[tuple[str, MatchConfig]]:
    for name in names:
        if name not in BUILTIN_ORDERS:
            raise ConfigValidationError(key="class.builtin", reason=f"unknown built-in class order `{name}`")
        integration = BUILTIN_ORDERS[name]
        yield name, integration.match
        for alternative in integration.alternatives:
            yield name, alternative


def _class_orders(config: Config) -> Iterator[ClassOrder]:
    """Compile each declared order once, even if several rules select it."""
    classes = config.class_
    orders = {
        key: _named_order(key, definition, classes=classes, sort=config.sort)
        for key, definition in classes.orders.items()
    }

    for name, match, automatic in _matches(classes):
        if name not in orders:
            orders[name] = _named_order(name, BUILTIN_ORDERS[name], classes=classes, sort=config.sort)

        yield dataclasses.replace(orders[name], match=_class_match(match), automatic=automatic)


def _class_match(match: MatchConfig) -> Condition:
    filters = GroupConfig(
        kind=match.kind, name=match.name, base=match.base, decorator=match.decorator, metaclass=match.metaclass
    )
    return _build_filter(filters, builtin_groups_by_name(BodyKind.MODULE))


def _named_order(
    name: str,
    definition: ClassOrderConfig | Integration,
    *,
    classes: ClassConfig,
    sort: Sort,
) -> ClassOrder:
    key = f"class.orders.{name}"
    shipped = BUILTIN_ORDERS.get(name)
    local = dict(shipped.groups) if shipped else {}
    written = classes.order if definition.order is None else definition.order

    plain_assignments = None
    if isinstance(definition, ClassOrderConfig):
        plain_assignments = definition.plain_assignments
        validate_local_groups(key, definition)
        local.update(definition.groups)

    return ClassOrder(
        name=name,
        match=ANYTHING,
        order=_build_order(
            f"{key}.order",
            written or (),
            body_kind=BodyKind.CLASS,
            groups={**classes.groups, **local},
            sort=sort,
        ),
        plain_assignments=plain_assignments,
        semantics=shipped.semantics if shipped else None,
    )
