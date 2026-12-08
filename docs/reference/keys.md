# Keys

## All keys

| Key | Default | Told in |
| --- | --- | --- |
| `preset` | `"ordnung"` | [Presets](../presets.md) |
| `exclude`, `extend-exclude` | the tools, caches and environments of a project, `[]` | [Some files](../guide/some-files.md#files-left-out) |
| `respect-gitignore` | `true` | [Some files](../guide/some-files.md#files-left-out) |
| `sort` | `"source"` | [The order of groups](../guide/group-order.md#sort) |
| `section-comments` | `"barrier"` | [Keep in place](../guide/keep-in-place.md#section-comments) |
| `formatter` | `"none"` | [With other tools](../guide/tools.md#a-formatter) |
| `safe-decorators`, `extend-safe-decorators` | [the default list](../reference/keys.md#the-default-config), `[]` | [Keep in place](../guide/keep-in-place.md#safe-decorators) |
| `registering-bases`, `extend-registering-bases` | the models of Django and of SQLAlchemy, `[]` | [Keep in place](../guide/keep-in-place.md#registering-bases) |
| `target-version` | from `requires-python`, else `"py312"` | [The config](../guide/configuration.md#target-version) |
| `module.group-order`, `class.group-order` | those of the preset | [The order of groups](../guide/group-order.md) |
| `module.groups`, `class.groups` | none, those of the preset | [Groups of your own](../guide/groups.md) |
| `class.builtin`, `class.overrides` | none | [Some classes](../guide/some-classes.md) |
| `overrides` | none | [Some files](../guide/some-files.md) |

## A full config

Every key and every form of an entry, in one config that ordnung takes as it is. Each comment says what a key takes;
the guides linked in [All keys](#all-keys) tell each in full.

```toml
[tool.ordnung]
preset = "ordnung"                      # "ordnung" | "pep8" | "cce": the orders and groups to start from
exclude = [".git", ".venv", "build", "dist"]  # patterns of .gitignore; replaces the default list
extend-exclude = ["migrations/"]        # adds to exclude
respect-gitignore = true                # what .gitignore files ignore is left out too
sort = "source"                         # inside a group: "source" | "name" | "calls"
section-comments = "barrier"            # "barrier" | "attach": what a comment with a blank line below it does
formatter = "ruff"                      # "none" | "ruff" | "black": each file ordnung changed goes through it
extend-safe-decorators = ["app.cache.*"]  # adds to safe-decorators: decorators that register nothing
extend-registering-bases = ["app.plugins.Plugin"]  # adds to registering-bases: their subclasses keep their order
target-version = "py312"                # "py312" to "py315"; not set: from requires-python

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
match = { kind = ["dataclass"], name = ["*Command"] }  # also base, decorator and metaclass; all must match
group-order = ["docstring", "field", "name:execute", "..."]
plain-assignments = "field"             # "class-variable" | "field": what x = 1 is in such a class

# ---------------------------------------------------------------- other settings for some files
[[tool.ordnung.overrides]]              # a later one wins over those before it
files = ["tests/**"]                    # patterns of .gitignore, from the directory of the config
sort = "name"
extend-safe-decorators = ["pytest.mark.*"]
module.group-order = ["...", "fixture", "test"]
class.group-order = ["factories", "..."]
class.groups.factories = { kind = ["method"], name = ["make_*"] }  # groups add to those above
```

## The default config

The settings with no config. The orders and the groups come from the preset: see [Presets](../presets.md).

??? example "Show"

    ```toml
    [tool.ordnung]
    preset = "ordnung"           # "ordnung" | "pep8" | "cce": the orders and groups to start from
    exclude = [
        ".bzr", ".direnv", ".eggs", ".git", ".git-rewrite", ".hg", ".ipynb_checkpoints", ".mypy_cache", ".nox",
        ".pants.d", ".pyenv", ".pytest_cache", ".pytype", ".ruff_cache", ".svn", ".tox", ".venv", ".vscode",
        "__pypackages__", "_build", "buck-out", "build", "dist", "node_modules", "site-packages", "venv",
    ]   # replaces the default list
    extend-exclude = []          # adds to it
    respect-gitignore = true     # what .gitignore files ignore is left out too
    sort = "source"              # the order inside a group: "source" | "name" | "calls"
    section-comments = "barrier" # "barrier" | "attach"
    formatter = "none"           # "none" | "ruff" | "black": what each file ordnung changed goes through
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
    # base classes that register their subclasses in order: those classes keep their order among themselves
    registering-bases = ["django.db.models.Model", "sqlalchemy.orm.DeclarativeBase"]
    extend-registering-bases = []  # adds to it
    target-version = "py312"     # not set: from requires-python; from 3.14 annotations are lazy
    ```
