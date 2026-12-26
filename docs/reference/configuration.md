# Settings

Choose `pyproject.toml` for project settings. The standalone tab covers both `ordnung.toml` and `.ordnung.toml`.
[Check which file wins](../tutorial/configuration.md#find-the-active-configuration)
or jump to the [default configuration](#the-default-config) and [full example](#full-example).

<div class="reference-lookup settings-index" data-filter="Find a setting" markdown>

| Key | Effect |
| --- | --- |
| [`preset`](#preset) | Choose initial orders |
| [`sort`](#sort) | Sort members within a group |
| [`formatter`](#formatter) | Format changed files |
| [`target-version`](#target-version) | Select Python annotation semantics |
| [`exclude`](#exclude) | Replace excluded paths |
| [`extend-exclude`](#extend-exclude) | Add excluded paths |
| [`respect-gitignore`](#respect-gitignore) | Read local ignore files |
| [`section-comments`](#section-comments) | Keep sections apart or attach comments |
| [`safe-decorators`](#safe-decorators) | Replace order-independent decorators |
| [`extend-safe-decorators`](#extend-safe-decorators) | Add order-independent decorators |
| [`registering-bases`](#registering-bases) | Replace bases that register subclasses |
| [`extend-registering-bases`](#extend-registering-bases) | Add bases that register subclasses |
| [`module.order`](#order) | Position top-level declarations |
| [`class.order`](#class-order) | Position class members |
| [`module.groups`](#groups) | Define custom module groups |
| [`class.groups`](#class-groups) | Define custom class groups |
| [`class.builtin`](#builtin) | Select automatic framework matches |
| [`class.orders.<name>.order`](#named-order) | Arrange members in a named order |
| [`class.orders.<name>.groups`](#named-groups) | Define groups for one named order |
| [`class.orders.<name>.plain-assignments`](#plain-assignments) | Classify unannotated assignments |
| [`class.rules`](#rules) | Pick an order for matching classes |
| [`overrides`](#overrides) | Change settings for matching paths |

</div>

## Project settings

### `preset`

Choose the module order, class order and automatic framework matches. Compare
[`ordnung`](presets.md#ordnung), [`minimal`](presets.md#minimal) and [`cce`](presets.md#cce).
Older configurations can use `"pep8"` as an alias for `"minimal"`.

Default value
:   `"ordnung"`

Type
:   `"ordnung" | "minimal" | "cce"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    preset = "minimal"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "minimal"
    ```

---

### `sort`

Choose how to [sort members within a group](../tutorial/sorting.md#compare-the-three-modes).
Group-specific settings take precedence. [Safety constraints](../advanced/safety.md) still apply.

Default value
:   `"source"`

Type
:   `"source" | "name" | "calls"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    sort = "calls"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    sort = "calls"
    ```

---

### `formatter`

Run [Ruff or Black](../integrations/formatters.md) on files that ordnung changed.
Use `"none"` to skip external formatting.

Default value
:   `"none"`

Type
:   `"none" | "ruff" | "black"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    formatter = "ruff"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    formatter = "ruff"
    ```

---

### `target-version`

Determine which annotations Python evaluates at import time. The interpreter running ordnung
must still understand the syntax in your files.

Default value
:   Inferred from [`project.requires-python`](../tutorial/configuration.md#python-version), fallback `"py312"`

Type
:   `"py312" | "py313" | "py314" | "py315"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    target-version = "py314"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    target-version = "py314"
    ```

## File selection

### `exclude`

Replace the patterns ordnung skips during [directory scans](../tutorial/configuration.md#file-selection).
Patterns use `.gitignore` syntax. Explicit paths bypass exclusions unless you pass `--force-exclude`.
Use [`extend-exclude`](#extend-exclude) to keep the defaults.

Default value
:   26 path patterns, including `.git`, `.venv` and `build`.

Type
:   `list[str]`

??? example "Show all exclusions"

    ```toml
    exclude = [
        ".bzr",
        ".direnv",
        ".eggs",
        ".git",
        ".git-rewrite",
        ".hg",
        ".ipynb_checkpoints",
        ".mypy_cache",
        ".nox",
        ".pants.d",
        ".pyenv",
        ".pytest_cache",
        ".pytype",
        ".ruff_cache",
        ".svn",
        ".tox",
        ".venv",
        ".vscode",
        "__pypackages__",
        "_build",
        "buck-out",
        "build",
        "dist",
        "node_modules",
        "site-packages",
        "venv",
    ]
    ```

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    exclude = [".git", ".venv", "build", "dist"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    exclude = [".git", ".venv", "build", "dist"]
    ```

---

### `extend-exclude`

Add patterns to [`exclude`](#exclude). Run `ordnung check --show-settings FILE`
to see the effective settings for a file.

Default value
:   `[]`

Type
:   `list[str]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    extend-exclude = ["generated/**", "vendor/**"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    extend-exclude = ["generated/**", "vendor/**"]
    ```

---

### `respect-gitignore`

Apply local `.gitignore` files during [directory discovery](../tutorial/configuration.md#file-selection).

Default value
:   `true`

Type
:   `bool`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    respect-gitignore = false
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    respect-gitignore = false
    ```

## Comments and registration

### `section-comments`

Choose whether a [section comment](../advanced/safety.md#comments-and-registration) followed by a blank
line blocks moves (`barrier`) or travels with the next declaration (`attach`).

Default value
:   `"barrier"`

Type
:   `"barrier" | "attach"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    section-comments = "attach"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    section-comments = "attach"
    ```

---

### `safe-decorators`

Replace the list of decorators whose application order is irrelevant. Use qualified name patterns.
Keep decorators that [register objects in sequence](../advanced/safety.md#comments-and-registration)
out of this list. To keep the defaults, use [`extend-safe-decorators`](#extend-safe-decorators).

Default value
:   25 decorator patterns, including `classmethod` and `functools.cache`.

Type
:   `list[str]`

??? example "Show all decorators"

    ```toml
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
    ```

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    safe-decorators = ["classmethod", "staticmethod", "property"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    safe-decorators = ["classmethod", "staticmethod", "property"]
    ```

---

### `extend-safe-decorators`

Add qualified name patterns to [`safe-decorators`](#safe-decorators).
For example, allow ordnung to move functions decorated with your own caching decorator.

Default value
:   `[]`

Type
:   `list[str]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    extend-safe-decorators = ["app.cache.memoize"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    extend-safe-decorators = ["app.cache.memoize"]
    ```

---

### `registering-bases`

Replace the list of base classes whose subclasses must retain
[registration order](../advanced/safety.md#comments-and-registration).
Use [`extend-registering-bases`](#extend-registering-bases) to keep the defaults.

Default value
:   `["django.db.models.Model", "sqlalchemy.orm.DeclarativeBase"]`

Type
:   `list[str]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    registering-bases = ["app.plugins.Plugin"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    registering-bases = ["app.plugins.Plugin"]
    ```

---

### `extend-registering-bases`

Add qualified base names to [`registering-bases`](#registering-bases).
For example, preserve the order in which your application registers plugins.

Default value
:   `[]`

Type
:   `list[str]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    extend-registering-bases = ["app.plugins.Plugin"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    extend-registering-bases = ["app.plugins.Plugin"]
    ```

## Orders and groups

### `module.order` { #order }

Arrange [module groups](../examples/module.md#group-lookup). Each entry can be a group name,
a [selector](../tutorial/configuration.md#extend-or-replace) or a [nested order](../advanced/nested-orders.md).
Here `"..."` keeps the other groups in their preset order and `"name:main"` places `main` before the main block.

Default value
:   [Module order from the selected preset](presets.md)

Type
:   `list[str | NestedOrder]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.module]
    order = ["...", "name:main", "main-block"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [module]
    order = ["...", "name:main", "main-block"]
    ```

---

### `class.order` { #class-order }

Arrange [class groups](../examples/class.md#group-lookup) with the same entries as
[`module.order`](#order). A [named order](#named-orders) can override this layout.
The example puts regular methods before properties.

Default value
:   [Class order from the selected preset](presets.md)

Type
:   `list[str | NestedOrder]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    order = ["...", "method", "property"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    order = ["...", "method", "property"]
    ```

---

### `module.groups` { #groups }

Map group names to [filters](filters.md#accepted-keys) and an optional [`sort`](#sort) mode.
List each group in [`module.order`](#order). This example groups parser functions before other functions.

Default value
:   `{}`

Type
:   `dict[str, Group]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.module]
    order = ["...", "parsers", "function"]
    groups.parsers = { kind = ["function"], name = ["parse_*"] }
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [module]
    order = ["...", "parsers", "function"]
    groups.parsers = { kind = ["function"], name = ["parse_*"] }
    ```

---

### `class.groups` { #class-groups }

Define [custom groups](../tutorial/custom-groups.md) of class members using
[filters](filters.md#accepted-keys) and an optional [`sort`](#sort) mode.
List each group in [`class.order`](#class-order). Here factory methods follow the docstring.
Your groups extend the preset's groups. A definition with the same name replaces the inherited one.

Default value
:   `{}` for `ordnung` and `minimal`. The [`cce` preset](presets.md#cce) defines `meta` and `relation-field`.

Type
:   `dict[str, Group]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    order = ["docstring", "factories", "..."]
    groups.factories = { kind = ["classmethod"], name = ["from_*"] }
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    order = ["docstring", "factories", "..."]
    groups.factories = { kind = ["classmethod"], name = ["from_*"] }
    ```

---

### `class.builtin` { #builtin }

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability }

Try [built-in class orders](../examples/index.md#built-in-class-orders) in sequence after
[explicit rules](#rules). Use `"..."` to keep inherited entries or `[]` to disable automatic selection.

Default value
:   [Nine automatic matches](presets.md#ordnung) for `ordnung` and `[]` for
    [`minimal`](presets.md#minimal) and [`cce`](presets.md#cce).

Type
:   `list[str]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    builtin = ["...", "sqlalchemy", "pytest"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    builtin = ["...", "sqlalchemy", "pytest"]
    ```

## Named class orders { #named-orders }

[Added in 0.6](../advanced/migration.md#move-a-class-override){ .availability }

Use an existing [framework name](framework-groups.md) to customize its layout.
For a new [named order](../advanced/orders.md), select the name with [`class.rules`](#rules).

### `class.orders.<name>.order` { #named-order }

Set the layout for classes that use this order. The entries follow [`class.order`](#class-order).
This example keeps the members of classes that use `OrderedMeta` in source order.

Default value
:   [Framework order](../examples/index.md#built-in-class-orders) or [`class.order`](#class-order)

Type
:   `list[str | NestedOrder]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.original]
    order = ["*"]

    [[tool.ordnung.class.rules]]
    match = { metaclass = ["app.registry.OrderedMeta"] }
    use = "original"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.original]
    order = ["*"]

    [[class.rules]]
    match = { metaclass = ["app.registry.OrderedMeta"] }
    use = "original"
    ```

---

### `class.orders.<name>.groups` { #named-groups }

Define [groups](#class-groups) visible only to this order.
The example puts operations first in service classes.

Default value
:   `{}`

Type
:   `dict[str, Group]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.service]
    order = ["docstring", "operations", "..."]
    groups.operations = { kind = ["method"], name = ["execute", "handle"] }

    [[tool.ordnung.class.rules]]
    match = { name = ["*Service"] }
    use = "service"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.service]
    order = ["docstring", "operations", "..."]
    groups.operations = { kind = ["method"], name = ["execute", "handle"] }

    [[class.rules]]
    match = { name = ["*Service"] }
    use = "service"
    ```

---

### `class.orders.<name>.plain-assignments` { #plain-assignments }

Choose how to classify [ordinary assignments](../advanced/orders.md#ordinary-assignments)
such as `count = 0` when the model leaves them undecided.
List the chosen group in `order` to give it a separate position.

Default value
:   [Depends on the class](../advanced/orders.md#ordinary-assignments)

Type
:   `"class-variable" | "field"`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.service]
    plain-assignments = "class-variable"
    order = ["docstring", "class-variable", "..."]

    [[tool.ordnung.class.rules]]
    match = { name = ["*Service"] }
    use = "service"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.service]
    plain-assignments = "class-variable"
    order = ["docstring", "class-variable", "..."]

    [[class.rules]]
    match = { name = ["*Service"] }
    use = "service"
    ```

---

### `class.rules` { #rules }

Apply the first matching rule before [automatic selection](../advanced/orders.md#choose-integrations).
Each rule pairs [`match` filters](filters.md#class-rule) with the [order name](#named-orders) in `use`.

Default value
:   `[]`

Type
:   `list[ClassRule]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [[tool.ordnung.class.rules]]
    match = { base = ["app.http.JsonRequest"] }
    use = "pydantic"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [[class.rules]]
    match = { base = ["app.http.JsonRequest"] }
    use = "pydantic"
    ```

## File overrides

### `overrides`

Apply [path-specific settings](../advanced/files.md) in sequence. Later matches take priority.
Each table requires `files`, a list of project-relative gitignore patterns.
You can [override](../advanced/files.md#merge-rules) `sort`, `extend-safe-decorators`,
`extend-registering-bases`, `module` and `class`.

Default value
:   `[]`

Type
:   `list[FileOverride]`

**Example usage:**

=== "pyproject.toml"

    ```toml { .copy }
    [[tool.ordnung.overrides]]
    files = ["tests/**"]
    class.builtin = ["...", "pytest"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [[overrides]]
    files = ["tests/**"]
    class.builtin = ["...", "pytest"]
    ```

## The default config

These common settings have the same effect as an empty `[tool.ordnung]` table.
Change only `preset` to switch between the [built-in layouts](presets.md).

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    preset = "ordnung"
    sort = "source"
    formatter = "none"
    section-comments = "barrier"
    respect-gitignore = true
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "ordnung"
    sort = "source"
    formatter = "none"
    section-comments = "barrier"
    respect-gitignore = true
    ```

The [`ordnung` preset](presets.md#ordnung) supplies [`module.order`](#order),
[`class.order`](#class-order) and [`class.builtin`](#builtin). Leave these lists out to inherit them.
An explicit list replaces the corresponding preset list unless it includes
[`"..."`](../tutorial/configuration.md#extend-or-replace).

Ordnung [infers the Python version](../tutorial/configuration.md#python-version) when you omit `target-version`.

## Full example

This project keeps the default integrations, enables two more and defines separate orders
for services and repositories. The last two rules select shipped orders for project-specific base classes.

=== "pyproject.toml"

    ```toml { .copy }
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

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "ordnung"
    formatter = "ruff"
    sort = "source"
    target-version = "py314"
    section-comments = "barrier"
    respect-gitignore = true

    extend-exclude = ["generated/**"]
    extend-safe-decorators = ["app.cache.memoize"]
    extend-registering-bases = ["app.plugins.Plugin"]

    [module]
    order = ["docstring", "import", "...", "handlers", "main-block"]
    groups.handlers = { decorator = ["litestar.get"] }

    [class]
    builtin = ["...", "sqlalchemy", "pytest"]
    order = [
        "docstring", "attribute", "factories",
        { group = "property", order = ["*", "private-property"], sort = "name" },
        "...",
    ]
    groups.factories = { kind = ["classmethod"], name = ["create_*"] }

    [class.orders.sqlalchemy]
    order = [
        "docstring", "dunder-variable", "constant", "column", "relationship",
        "attribute", "declared-attribute", "validator", "hybrid", "...",
    ]

    [class.orders.pydantic]
    order = [
        "docstring", "name:model_config", "constant", "class-variable", "field",
        "private-attribute", "name:model_post_init", "validator", "serializer",
        "computed-field", "...",
    ]

    [class.orders.service]
    plain-assignments = "class-variable"
    order = ["docstring", "attribute", "name:__init__", "name:__call__", "operations", "..."]
    groups.operations = { kind = ["method"], name = ["execute", "handle"] }

    [class.orders.repository]
    order = ["docstring", "attribute", "name:__init__", "reads", "writes", "..."]
    groups.reads = { kind = ["method"], name = ["get*", "list*", "find*"] }
    groups.writes = { kind = ["method"], name = ["add*", "update*", "delete*"] }

    [[class.rules]]
    match = { name = ["*Service", "*UseCase"] }
    use = "service"

    [[class.rules]]
    match = { name = ["*Repository"] }
    use = "repository"

    [[class.rules]]
    match = { base = ["app.database.Model"] }
    use = "sqlalchemy"

    [[class.rules]]
    match = { base = ["app.http.JsonRequest"] }
    use = "pydantic"

    [[overrides]]
    files = ["tests/**"]
    module.order = ["...", "fixture", "test"]

    [[overrides]]
    files = ["legacy/**"]
    class.builtin = []
    class.rules = []
    class.order = ["*"]
    ```
