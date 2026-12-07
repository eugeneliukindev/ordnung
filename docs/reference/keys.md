# Keys

## All keys

| Key | Default | Told in |
| --- | --- | --- |
| `target-version` | from `requires-python`, else `"py312"` | [`target-version`](../guide/settings.md#target-version) |
| `exclude`, `extend-exclude` | the tools, caches and environments of a project, `[]` | [Some files](../guide/some-files.md#files-left-out) |
| `respect-gitignore` | `true` | [Some files](../guide/some-files.md#files-left-out) |
| `section-comments` | `"barrier"` | [`section-comments`](../guide/settings.md#section-comments) |
| `sort` | `"source"` | [`sort`](../guide/settings.md#sort) |
| `safe-decorators`, `extend-safe-decorators` | [the default list](../reference/keys.md#the-default-config), `[]` | [`safe-decorators`](../guide/settings.md#safe-decorators) |
| `formatter` | `"none"` | [`formatter`](../guide/settings.md#formatter) |
| `preset` | `"ordnung"` | [`preset`](../presets.md) |
| `module.group-order`, `class.group-order` | those of the preset | [The order of groups](../guide/group-order.md) |
| `module.groups`, `class.groups` | none, those of the preset | [Groups of your own](../guide/groups.md) |
| `class.overrides`, `class.builtin` | none | [Some classes](../guide/some-classes.md) |
| `overrides` | none | [Some files](../guide/some-files.md) |

## A full config

Every key and every form of an entry, in one config that ordnung takes as it is. Each comment says what a key takes;
the guides linked in [All keys](#all-keys) tell each in full.

```toml
[tool.ordnung]
target-version = "py312"                # "py312" to "py315"; not set: from requires-python
exclude = [".git", ".venv", "build", "dist"]  # patterns of .gitignore; replaces the default list
extend-exclude = ["migrations/"]        # adds to exclude
respect-gitignore = true                # what .gitignore files ignore is left out too
section-comments = "barrier"            # "barrier" | "attach": what a comment with a blank line below it does
sort = "source"                         # inside a group: "source" | "name" | "calls"
extend-safe-decorators = ["app.cache.*"]  # adds to safe-decorators: decorators that register nothing
formatter = "ruff"                      # "none" | "ruff" | "black": each file ordnung changed goes through it
preset = "ordnung"                      # "ordnung" | "pep8" | "cce": the orders and groups to start from

# ---------------------------------------------------------------- the order of a module, top down
[tool.ordnung.module]
group-order = [
    "docstring",                        # a built-in group
    "import",
    "settings",                         # a group of your own, from module.groups
    "...",                              # the groups of the preset not listed here, in its order
    "handlers",
    "name:main",                        # one member, by its name
    "private",                          # each private member no private-<group> takes
    "*",                                # each member of no group listed
]

[tool.ordnung.module.groups]            # a member matches a group when it matches all of its filters
settings = { value = ["*Settings"] }    # what it is assigned
handlers = { kind = ["function"], name = ["on_*"], async = true, sort = "name" }

# ---------------------------------------------------------------- the order of a class, top down
[tool.ordnung.class]
group-order = [
    "docstring",
    "field",
    "managers",
    "views",
    { group = "property", group-order = ["*", "private-property"], sort = "name" },  # a nested order
    "...",
    "receivers",
    "internals",
]
builtin = ["django", "enum", "pydantic", "pytest", "sqlalchemy", "unittest"]  # orders ordnung ships

[tool.ordnung.class.groups]
managers = { kind = ["class-variable"], annotation = ["*Manager"] }  # its annotation
views = { kind = ["nested-class"], base = ["*View"] }                # a base class
receivers = { decorator = ["django.dispatch.receiver"] }            # a decorator
internals = { kind = ["method"], visibility = ["private", "mangled"] }  # also public, dunder, sunder

# ---------------------------------------------------------------- an order of some classes
[[tool.ordnung.class.overrides]]        # the first whose match matches a class wins
name = "commands"                       # how ordnung names it in its reports
match = { kind = ["dataclass"], name = ["*Command"] }  # also base and decorator; all must match
group-order = ["docstring", "field", "name:execute", "..."]
plain-assignments = "field"             # "class-variable" | "field": what x = 1 is in such a class

# ---------------------------------------------------------------- other settings for some files
[[tool.ordnung.overrides]]              # a later one wins over those before it
files = ["tests/**"]                    # patterns of .gitignore, from the directory of the config
sort = "name"
extend-safe-decorators = ["pytest.mark.*"]
module.group-order = ["...", "fixture", "test"]
class.groups.factories = { kind = ["method"], name = ["make_*"] }  # groups add to those above
class.group-order = ["factories", "..."]
```

## The default config

The settings with no config. The orders and the groups come from the preset: see [Presets](../presets.md).

??? example "Show"

    ```toml
    [tool.ordnung]
    target-version = "py312"     # not set: from requires-python; from 3.14 annotations are lazy
    exclude = [
        ".bzr", ".direnv", ".eggs", ".git", ".git-rewrite", ".hg", ".ipynb_checkpoints", ".mypy_cache", ".nox",
        ".pants.d", ".pyenv", ".pytest_cache", ".pytype", ".ruff_cache", ".svn", ".tox", ".venv", ".vscode",
        "__pypackages__", "_build", "buck-out", "build", "dist", "node_modules", "site-packages", "venv",
    ]   # replaces the default list
    extend-exclude = []          # adds to it
    respect-gitignore = true     # what .gitignore files ignore is left out too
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
