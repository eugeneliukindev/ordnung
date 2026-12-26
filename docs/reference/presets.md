# Presets

The [`preset` setting](configuration.md#preset) selects the starting [module order](configuration.md#order),
[class order](configuration.md#class-order) and [automatic framework matches](configuration.md#builtin).
Changing it leaves [general settings](configuration.md#the-default-config) such as `sort` and `formatter` alone.

Copy the short example to select a preset. Expand the list below it to inspect what you inherit.
If you write out a list yourself, use [`"..."`](../tutorial/configuration.md#extend-or-replace)
to keep the remaining entries from the preset. Run `ordnung check --show-settings FILE` to see the result.

## `ordnung`

The default preset places imports, loggers, types and data above classes and functions.
In a regular class, constructors come before other methods. Private methods follow public ones.
Model fields share the `attribute` position unless you list `field` separately.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    preset = "ordnung"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "ordnung"
    ```

??? example "Show the orders and automatic matches for ordnung"

    ```toml
    [module]
    order = [
        "docstring", "future-import", "dunder-variable", "import", "type-checking",
        "logger", "type-parameter", "new-type", "type-alias", "constant", "variable",
        "exception", "protocol", "abstract-class", "enum", "typed-dict", "named-tuple",
        "class", "function", "private-class", "private-function", "*", "main-block",
    ]

    [class]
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

An [automatic match](../examples/index.md#built-in-class-orders) can select a framework's own class order.
Dataclasses and msgspec structs inherit `class.order` unless you customize their named orders.

## `minimal`

Keep the module header first. In a class, put the docstring and attributes before
`__new__`, `__init__` and `__post_init__`. These three methods keep their relative order,
as do the remaining members. Automatic framework matching is off.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    preset = "minimal"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "minimal"
    ```

??? example "Show the orders and automatic matches for minimal"

    ```toml
    [module]
    order = ["docstring", "future-import", "dunder-variable", "import", "*"]

    [class]
    order = ["docstring", "attribute", "initialization", "*"]
    builtin = []
    ```

Existing configurations can use `preset = "pep8"`. Exported settings use `minimal`.

## `cce`

Follow the conventions of `flake8-class-attributes-order`. This preset uses the same module order
as [`ordnung`](#ordnung). It places a nested `Meta` class immediately after the docstring
and separates relation fields from other fields. Automatic framework matching is off.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    preset = "cce"
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    preset = "cce"
    ```

??? example "Show the orders, groups and automatic matches for cce"

    ```toml
    [module]
    order = [
        "docstring", "future-import", "dunder-variable", "import", "type-checking",
        "logger", "type-parameter", "new-type", "type-alias", "constant", "variable",
        "exception", "protocol", "abstract-class", "enum", "typed-dict", "named-tuple",
        "class", "function", "private-class", "private-function", "*", "main-block",
    ]

    [class]
    order = [
        "docstring", "meta", "nested-class", "constant", "class-variable",
        "attribute", "field", "relation-field",
        "name:__new__", "name:__init__", "name:__post_init__",
        "name:__str__", "name:save", "name:delete",
        "property", "private-property", "staticmethod", "private-staticmethod",
        "classmethod", "private-classmethod", "method", "private-method",
        "dunder-method", "*",
    ]
    builtin = []

    [class.groups.meta]
    kind = ["nested-class"]
    name = ["Meta"]

    [class.groups.relation-field]
    value = ["*ForeignKey", "*ManyToManyField", "*OneToOneField", "*GenericRelation"]
    ```

See how the [`meta` and `relation-field` groups](../examples/class.md#preset-groups) match declarations.
