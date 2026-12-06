# Keys

## All keys

| Key | Default | Told in |
| --- | --- | --- |
| `target-version` | from `requires-python`, else `"py312"` | [`target-version`](../guide/settings.md#target-version) |
| `exclude`, `extend-exclude` | `[".git", ".venv", "build", "dist"]`, `[]` | [Some files](../guide/some-files.md) |
| `section-comments` | `"barrier"` | [`section-comments`](../guide/settings.md#section-comments) |
| `sort` | `"source"` | [`sort`](../guide/settings.md#sort) |
| `safe-decorators`, `extend-safe-decorators` | [the default list](../reference/keys.md#the-default-config), `[]` | [`safe-decorators`](../guide/settings.md#safe-decorators) |
| `formatter` | `"none"` | [`formatter`](../guide/settings.md#formatter) |
| `preset` | `"ordnung"` | [`preset`](../presets.md) |
| `module.group-order`, `class.group-order` | those of the preset | [The order of groups](../guide/group-order.md) |
| `module.groups`, `class.groups` | none, those of the preset | [Groups of your own](../guide/groups.md) |
| `class.overrides`, `class.builtin` | none | [Some classes](../guide/some-classes.md) |
| `overrides` | none | [Some files](../guide/some-files.md) |

## The default config

The settings with no config. The orders and the groups come from the preset: see [Presets](../presets.md).

??? example "Show"

    ```toml
    [tool.ordnung]
    target-version = "py312"     # not set: from requires-python; from 3.14 annotations are lazy
    exclude = [".git", ".venv", "build", "dist"]   # replaces the default list
    extend-exclude = []          # adds to it
    section-comments = "barrier" # "barrier" | "attach"
    sort = "source"              # the order inside a group: "source" | "name" | "calls"
    # decorators that register nothing: what they decorate moves freely; the rest keep their order among themselves
    safe-decorators = [
        "abc.abstractmethod",
        "attrs.define",
        "attrs.frozen",
        "classmethod",
        "contextlib.asynccontextmanager",
        "contextlib.contextmanager",
        "dataclasses.dataclass",
        "enum.unique",
        "functools.cache",
        "functools.cached_property",
        "functools.lru_cache",
        "functools.singledispatch",
        "functools.singledispatchmethod",
        "functools.total_ordering",
        "functools.wraps",
        "property",
        "pytest.fixture",
        "pytest.mark.*",
        "staticmethod",
        "typing.final",
        "typing.no_type_check",
        "typing.overload",
        "typing.override",
        "typing.runtime_checkable",
        "warnings.deprecated",
    ]
    extend-safe-decorators = []  # adds to it
    formatter = "none"           # "none" | "ruff" | "black": what each file ordnung changed goes through
    preset = "ordnung"           # "ordnung" | "pep8" | "cce": the groups and the orders below
    ```
