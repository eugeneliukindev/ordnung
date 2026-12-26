# Configuration reference

Use the tables below in `pyproject.toml`. In `ordnung.toml` or `.ordnung.toml`,
drop the `tool.ordnung` prefix. See [configuration discovery](../tutorial/configuration.md).

## Project keys

| Key | Default | Accepted values or effect |
| --- | --- | --- |
| `preset` | `"ordnung"` | [ordnung, minimal or cce](presets.md) |
| `sort` | `"source"` | [source, name or calls](../tutorial/sorting.md) |
| `formatter` | `"none"` | [none, ruff or black](../integrations/formatters.md) |
| `target-version` | Inferred, fallback `"py312"` | `py312` through `py315` |
| `exclude` | Common caches, environments and build paths | Replace directory exclusions |
| `extend-exclude` | `[]` | Add ignore patterns |
| `respect-gitignore` | `true` | Respect local `.gitignore` files |
| `section-comments` | `"barrier"` | `barrier` or `attach` |
| `safe-decorators`, `extend-safe-decorators` | Built-in list, `[]` | Replace or extend [order-independent decorators](../advanced/safety.md) |
| `registering-bases`, `extend-registering-bases` | Django and SQLAlchemy bases, `[]` | Replace or extend bases with ordered subclasses |
| `overrides` | Empty | [Per-file settings](../advanced/files.md) |

Use `ordnung check --show-settings FILE` for the expanded lists, effective preset and selected
configuration. Use `ordnung groups FILE` to see which order a specific class uses.

## Order keys

| Key | Meaning |
| --- | --- |
| `module.order`, `class.order` | [Order entries](../tutorial/order.md) or [nested blocks](../advanced/nested-orders.md) |
| `module.groups`, `class.groups` | Named [filters](../tutorial/custom-groups.md#filters) scoped to the body |
| `class.builtin` | [Automatic matches](../examples/index.md#built-in-class-orders) in priority order |
| `class.orders.<name>.order` | An order inherited from the integration or general class order |
| `class.orders.<name>.groups` | Filters available only in this named order |
| `class.orders.<name>.plain-assignments` | `"class-variable"` or `"field"` |
| `class.rules` | [First matching rule](../advanced/orders.md) with `match` and `use` |

## The default config

An empty `[tool.ordnung]` uses the following orders. Most projects only need to
[move a few groups](../tutorial/order.md#extend-or-replace) with `"..."`.

```toml
[tool.ordnung]
preset = "ordnung"
sort = "source"
formatter = "none"
section-comments = "barrier"
respect-gitignore = true

[tool.ordnung.module]
order = [
    "docstring", "future-import", "dunder-variable", "import", "type-checking",
    "logger", "type-parameter", "new-type", "type-alias", "constant", "variable",
    "exception", "protocol", "abstract-class", "enum", "typed-dict", "named-tuple",
    "class", "function", "private-class", "private-function", "*", "main-block",
]

[tool.ordnung.class]
order = [
    "docstring", "dunder-variable", "constant", "class-variable", "attribute",
    "nested-class",
    "name:__new__", "name:__init__", "name:__post_init__",
    "classmethod", "staticmethod", "abstract-method", "property", "method",
    "dunder-method", "private-method", "mangled-method", "*",
]

builtin = [
    "enum", "unittest", "pydantic", "django", "drf",
    "attrs", "dataclass", "msgspec", "sqlmodel",
]
```

Omit `target-version` for [version inference](../tutorial/configuration.md#python-version).
The [integration examples](../examples/index.md#built-in-class-orders) show what each
entry in `builtin` selects. Use `builtin = ["...", "sqlalchemy", "pytest"]` to add both
optional integrations.

## Full example

This project keeps the default integrations, enables two more and defines separate orders
for services and repositories. The last two rules select shipped orders for project-specific base classes.

```toml
[tool.ordnung]
preset = "ordnung"
formatter = "ruff"
sort = "source"
target-version = "py314"
section-comments = "barrier"
respect-gitignore = true

extend-exclude = ["generated/**"]
extend-safe-decorators = ["app.cache.memoize"]
extend-registering-bases = ["app.plugins.Plugin"]

[tool.ordnung.module]
order = ["docstring", "import", "...", "handlers", "main-block"]
groups.handlers = { decorator = ["litestar.get"] }

[tool.ordnung.class]
builtin = ["...", "sqlalchemy", "pytest"]
order = [
    "docstring", "attribute", "factories",
    { group = "property", order = ["*", "private-property"], sort = "name" },
    "...",
]
groups.factories = { kind = ["classmethod"], name = ["create_*"] }

[tool.ordnung.class.orders.sqlalchemy]
order = [
    "docstring", "dunder-variable", "constant", "column", "relationship",
    "attribute", "declared-attribute", "validator", "hybrid", "...",
]

[tool.ordnung.class.orders.pydantic]
order = [
    "docstring", "name:model_config", "constant", "class-variable", "field",
    "private-attribute", "name:model_post_init", "validator", "serializer",
    "computed-field", "...",
]

[tool.ordnung.class.orders.service]
plain-assignments = "class-variable"
order = ["docstring", "attribute", "name:__init__", "name:__call__", "operations", "..."]
groups.operations = { kind = ["method"], name = ["execute", "handle"] }

[tool.ordnung.class.orders.repository]
order = ["docstring", "attribute", "name:__init__", "reads", "writes", "..."]
groups.reads = { kind = ["method"], name = ["get*", "list*", "find*"] }
groups.writes = { kind = ["method"], name = ["add*", "update*", "delete*"] }

[[tool.ordnung.class.rules]]
match = { name = ["*Service", "*UseCase"] }
use = "service"

[[tool.ordnung.class.rules]]
match = { name = ["*Repository"] }
use = "repository"

[[tool.ordnung.class.rules]]
match = { base = ["app.database.Model"] }
use = "sqlalchemy"

[[tool.ordnung.class.rules]]
match = { base = ["app.http.JsonRequest"] }
use = "pydantic"

[[tool.ordnung.overrides]]
files = ["tests/**"]
module.order = ["...", "fixture", "test"]

[[tool.ordnung.overrides]]
files = ["legacy/**"]
class.builtin = []
class.rules = []
class.order = ["*"]
```
