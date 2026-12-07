# Presets

A preset is a whole order, of a module and of a class, ready to take. Your `group-order`, `groups` and `"..."` then
change it piece by piece.

```toml
[tool.ordnung]
preset = "ordnung"
```

| Preset | For |
| --- | --- |
| **`ordnung`** (default, recommended) | most projects; it keeps to the order wemake-python-styleguide checks, `WPS338` |
| `pep8` | taking ordnung in bit by bit: it moves little, so the first diff is small |
| `cce` | projects that run flake8-class-attributes-order: it keeps to its check, `CCE001` |

## Why `ordnung` orders so

Each entry of `ordnung` follows one rule:

| Rule | In a module | In a class |
| --- | --- | --- |
| the head, as PEP 8 has it | docstring, `__future__`, `__all__`, imports | docstring, `__slots__` and the like |
| first what the rest reads | the logger, types, constants, variables | constants, class variables, fields |
| how it is made | | `__init_subclass__`, `__new__`, `__init__`, ..., class methods |
| contracts before what fulfills them | protocols, abstract classes | abstract methods |
| the words of the domain before what acts | exceptions, enums, typed dicts, named tuples | |
| what acts | classes, functions | properties, methods, special methods, static methods |
| public before private | the private classes and functions after all the public ones | private members at the end |
| the entry point last | `if __name__ == "__main__":` | |

What a member depends on as the module is imported still goes above it: see [What ordnung never moves](reference/safety.md).

## One file in each preset

=== "Before"

    ```python
    def _read(path):
        return path.read_text()


    class Order:
        def _check(self):
            pass

        def __repr__(self):
            return f"Order({self.total})"

        def add(self, item):
            self.items.append(item)

        @property
        def total(self):
            return sum(self.items)

        def __init__(self):
            self.items = []

        items: list[int]


    def load(path):
        return Order()


    _cache = {}
    LIMIT = 100
    ```

=== "`ordnung`"

    ```python
    LIMIT = 100


    _cache = {}


    class Order:
        items: list[int]

        def __init__(self):
            self.items = []

        @property
        def total(self):
            return sum(self.items)

        def add(self, item):
            self.items.append(item)

        def __repr__(self):
            return f"Order({self.total})"

        def _check(self):
            pass


    def load(path):
        return Order()


    def _read(path):
        return path.read_text()
    ```

=== "`pep8`"

    ```python
    def _read(path):
        return path.read_text()


    class Order:
        items: list[int]

        def __init__(self):
            self.items = []

        def _check(self):
            pass

        def __repr__(self):
            return f"Order({self.total})"

        def add(self, item):
            self.items.append(item)

        @property
        def total(self):
            return sum(self.items)


    def load(path):
        return Order()


    _cache = {}
    LIMIT = 100
    ```

=== "`cce`"

    ```python
    LIMIT = 100


    _cache = {}


    class Order:
        items: list[int]

        def __init__(self):
            self.items = []

        @property
        def total(self):
            return sum(self.items)

        def add(self, item):
            self.items.append(item)

        def _check(self):
            pass

        def __repr__(self):
            return f"Order({self.total})"


    def load(path):
        return Order()


    def _read(path):
        return path.read_text()
    ```

## Where each preset puts what

| | `ordnung` | `pep8` | `cce` |
| --- | --- | --- | --- |
| The head of a module | docstring, `__future__`, `__all__`, imports | the same | the same |
| The rest of a module | loggers, types, constants, variables; protocols and abstract classes; exceptions, enums, typed dicts and named tuples; classes, functions | as written | as `ordnung` |
| Private classes and functions | after all the public classes and functions | as written | as `ordnung` |
| The data of a class | constants, class variables, fields | fields | `Meta`, nested classes, constants, fields |
| How a class is made | `__init_subclass__`, `__new__`, `__init__`, ..., class methods | `__init__` and the like | `__new__`, `__init__`, `__post_init__`, `__str__`, `save`, `delete` |
| What a class does | abstract methods, properties, methods, special methods, static methods | as written | properties, static methods, class methods, methods, special methods |
| Private members of a class | at the end | as written | after the public ones of their group |

## Recipes

A recipe changes one thing of `ordnung`. Recipes for a class and for a module go together.

??? example "Special methods right after `__init__`, as the standard library and attrs write them"

    ```toml
    [tool.ordnung.class]
    group-order = [
        "docstring",
        "dunder-variable",
        "constant",
        "class-variable",
        "field",
        "nested-class",
        "name:__init_subclass__",
        "name:__new__",
        "name:__init__",
        "name:__post_init__",
        "name:__call__",
        "name:__await__",
        "classmethod",
        "dunder-method",
        "...",
    ]
    ```

    ```python
    LIMIT = 100


    _cache = {}


    class Order:
        items: list[int]

        def __init__(self):
            self.items = []

        def __repr__(self):
            return f"Order({self.total})"

        @property
        def total(self):
            return sum(self.items)

        def add(self, item):
            self.items.append(item)

        def _check(self):
            pass


    def load(path):
        return Order()


    def _read(path):
        return path.read_text()
    ```

??? example "All that is private at the end of a module, for a module read as an API"

    ```toml
    [tool.ordnung.module]
    group-order = [
        "docstring",
        "future-import",
        "dunder-variable",
        "import",
        "logger",
        "type-var",
        "type-alias",
        "constant",
        "variable",
        "protocol",
        "abstract-class",
        "exception",
        "enum",
        "typed-dict",
        "named-tuple",
        "class",
        "function",
        "*",
        "private",
        "main-block",
    ]
    ```

    ```python
    LIMIT = 100


    class Order:
        items: list[int]

        def __init__(self):
            self.items = []

        @property
        def total(self):
            return sum(self.items)

        def add(self, item):
            self.items.append(item)

        def __repr__(self):
            return f"Order({self.total})"

        def _check(self):
            pass


    def load(path):
        return Order()


    def _read(path):
        return path.read_text()


    _cache = {}
    ```

??? example "Fixtures, then tests, in the modules of tests"

    ```toml
    [[tool.ordnung.overrides]]
    files = ["tests/**"]
    module.group-order = ["...", "fixture", "test"]
    ```

    The helpers of a module of tests stay at the top, its fixtures go below them, and its tests last.

## Each preset written out

A key of your config replaces the one of the preset; groups add.

### `ordnung`

The default and our recommendation.

??? example "Show"

    ```toml
    [tool.ordnung.module]
    group-order = [
        "docstring",
        "future-import",
        "dunder-variable",
        "import",
        "logger",
        "type-var",
        "type-alias",
        "constant",
        "variable",
        "protocol",
        "abstract-class",
        "exception",
        "enum",
        "typed-dict",
        "named-tuple",
        "class",
        "function",
        "private-class",
        "private-function",
        "*",
        "main-block",
    ]

    [tool.ordnung.class]
    group-order = [
        "docstring",
        "dunder-variable",
        "constant",
        "class-variable",
        "field",
        "nested-class",
        "name:__init_subclass__",
        "name:__new__",
        "name:__init__",
        "name:__post_init__",
        "name:__call__",
        "name:__await__",
        "classmethod",
        "abstract-method",
        "property",
        "method",
        "dunder-method",
        "staticmethod",
        "*",
        "private",
        "mangled",
    ]
    ```

### `pep8`

The head of a module as PEP 8 has it; the rest as written.

??? example "Show"

    ```toml
    [tool.ordnung.module]
    group-order = [
        "docstring",
        "future-import",
        "dunder-variable",
        "import",
        "*",
    ]

    [tool.ordnung.class]
    group-order = [
        "docstring",
        "field",
        "init",
        "*",
    ]

    [tool.ordnung.class.groups]
    init = { name = ["__init_subclass__", "__new__", "__init__", "__post_init__", "__call__", "__await__"] }
    ```

### `cce`

The order flake8-class-attributes-order checks.

??? example "Show"

    ```toml
    [tool.ordnung.module]
    group-order = [
        "docstring",
        "future-import",
        "dunder-variable",
        "import",
        "logger",
        "type-var",
        "type-alias",
        "constant",
        "variable",
        "protocol",
        "abstract-class",
        "exception",
        "enum",
        "typed-dict",
        "named-tuple",
        "class",
        "function",
        "private-class",
        "private-function",
        "*",
        "main-block",
    ]

    [tool.ordnung.class]
    group-order = [
        "docstring",
        "meta",
        "nested-class",
        "constant",
        "class-variable",
        "field",
        "outer-fields",
        "name:__new__",
        "name:__init__",
        "name:__post_init__",
        "name:__str__",
        "name:save",
        "name:delete",
        "property",
        "private-property",
        "staticmethod",
        "private-staticmethod",
        "classmethod",
        "private-classmethod",
        "method",
        "private-method",
        "dunder-method",
        "*",
    ]

    [tool.ordnung.class.groups]
    meta = { kind = ["nested-class"], name = ["Meta"] }
    outer-fields = { value = ["*ForeignKey", "*ManyToManyField", "*OneToOneField", "*GenericRelation"] }
    ```
