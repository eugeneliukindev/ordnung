# Some classes

`[[tool.ordnung.class.overrides]]` gives some classes an order of their own. It is a list, as `[[tool.mypy.overrides]]`
is.

## Config

```toml
[tool.ordnung.class.groups]
factories = { kind = ["method"], name = ["make_*"] }

[[tool.ordnung.class.overrides]]
name = "tests"
match = { name = ["Test*"] }
group-order = ["fixture", "name:setup_method", "factories", "test", "*"]
```

## Keys

| Key | Required | Value |
| --- | --- | --- |
| `match` | yes | the classes: `kind` (groups of a module, such as `enum`), `name`, `base`, `decorator`, `metaclass`; `{}` matches all |
| `group-order` | yes | [the order of the groups](group-order.md) of a class, of [`class.groups`](groups.md) among them |
| `name` | no | how `ordnung groups` names it; `class.overrides[<index>]` when left out |
| `plain-assignments` | no | an assignment with no annotation is a `"class-variable"` (default) or a `"field"`, as in Django |

## A class kept as written

Some classes mean something by the order of their members, in a way ordnung cannot see: an ORM that makes the
columns of a table in the order of its fields, a registry that reads the attributes of a class in order. Give them
one entry, `"*"`: every member goes to it, and inside it the members keep the order they are written in.

```toml
[[tool.ordnung.class.overrides]]
name = "orm-models"
match = { metaclass = ["myorm.ModelMeta"] }  # or base, decorator, name
group-order = ["*"]
```

=== "Before"

    ```python
    from myorm import ModelMeta


    class User(metaclass=ModelMeta):
        def save(self):
            pass

        LIMIT = 10
        name = "user"


    class Report:
        def save(self):
            pass

        LIMIT = 10
    ```

=== "Without the override"

    ```python
    from myorm import ModelMeta


    class User(metaclass=ModelMeta):
        LIMIT = 10
        name = "user"

        def save(self):
            pass


    class Report:
        LIMIT = 10

        def save(self):
            pass
    ```

    Both classes take the order of the preset.

=== "With the override"

    ```python
    from myorm import ModelMeta


    class User(metaclass=ModelMeta):
        def save(self):
            pass

        LIMIT = 10
        name = "user"


    class Report:
        LIMIT = 10

        def save(self):
            pass
    ```

    `User` stays as written; `Report` matches no override and takes the order of the preset.

!!! warning

    `"*"` keeps the order of the source by [`sort`](group-order.md#sort): with `sort = "name"` in the config, the
    members of such a class are sorted by name.

- `metaclass` matches the metaclass written on the class itself, `class User(metaclass=ModelMeta)`. A class that gets
  its metaclass from a base matches by `base`.
- A metaclass or `__init_subclass__` that registers the subclasses in order is another case: the classes themselves
  keep their order, see [`registering-bases`](keep-in-place.md#registering-bases).

## Built-in orders

ordnung ships orders for common classes. Take them by name:

```toml
[tool.ordnung.class]
builtin = ["pytest", "django"]
```

| Name | For | The order |
| --- | --- | --- |
| `django` | a subclass of `django.db.models.Model`, where an assignment with no annotation is a field | as the coding style of Django has it: the fields, the managers, `class Meta`, `__str__` and the other magic methods, `save()`, `get_absolute_url()`, the rest |
| `pytest` | a class named `Test*` | the fixtures, `setup*` and `teardown*`, the tests, the rest; the tests keep their order, which is the order pytest runs them in |
| `enum` | a subclass of `Enum` and the like | `_ignore_` and the like, the members, the rest |
| `pydantic` | a subclass of `pydantic.BaseModel` or `pydantic_settings.BaseSettings` | `model_config`, the fields, the validators and serializers, then the methods as `ordnung` orders them |
| `sqlalchemy` | a subclass of `sqlalchemy.orm.DeclarativeBase`, or of a class named `Base`, where an assignment with no annotation is a column | `__tablename__` and `__table_args__`, the columns, the hybrid properties, then the methods |
| `unittest` | a subclass of `unittest.TestCase` or of a test case of Django | `setUpClass` and the like, `setUp` and `tearDown`, the tests, the rest |

A class takes the first order that matches:

1. `class.overrides`, in the order written;
2. `class.builtin`, in the order listed;
3. `class.group-order`.

!!! note

    A base class is followed inside the file only: a model over an abstract model of another module matches by a glob,
    such as `base = ["*Model"]`.

## A built-in order is an override

A built-in order is an entry of `class.overrides` that ordnung writes for you, with the groups it brings. Your own
overrides are tried before it: an override whose `match` matches the same classes takes its place. To change a built-in
order, copy it from below into your config and change it there; it may stay in `class.builtin`, as yours wins.

??? example "`django`"

    ```toml
    [tool.ordnung.class.groups]
    managers = { value = ["django.db.models.Manager", "*Manager"] }

    [[tool.ordnung.class.overrides]]
    name = "django"
    match = { base = ["django.db.models.Model"] }
    group-order = [
        "docstring",
        "field",
        "managers",
        "nested-class",
        "dunder-method",
        "name:save",
        "name:get_absolute_url",
        "*",
    ]
    plain-assignments = "field"
    ```

??? example "`pytest`"

    ```toml
    [tool.ordnung.class.groups]
    setup = { kind = ["method"], name = ["setup*", "teardown*", "setUp*", "tearDown*", "asyncSetUp", "asyncTearDown"] }

    [[tool.ordnung.class.overrides]]
    name = "pytest"
    match = { name = ["Test*"] }
    group-order = ["docstring", "fixture", "setup", "test", "*"]
    ```

??? example "`enum`"

    ```toml
    [[tool.ordnung.class.overrides]]
    name = "enum"
    match = { kind = ["enum"] }
    group-order = ["docstring", "sunder-variable", "field", "*"]
    ```

??? example "`pydantic`"

    ```toml
    [tool.ordnung.class.groups]
    validators = { decorator = ["pydantic.field_validator", "pydantic.model_validator", "pydantic.field_serializer", "pydantic.model_serializer", "pydantic.validator", "pydantic.root_validator"] }

    [[tool.ordnung.class.overrides]]
    name = "pydantic"
    match = { base = ["pydantic.BaseModel", "pydantic.main.BaseModel", "pydantic_settings.BaseSettings"] }
    group-order = [
        "docstring",
        "name:model_config",
        "constant",
        "class-variable",
        "field",
        "validators",
        "classmethod",
        "abstract-method",
        "property",
        "method",
        "dunder-method",
        "staticmethod",
        "*",
    ]
    ```

??? example "`sqlalchemy`"

    ```toml
    [tool.ordnung.class.groups]
    hybrids = { decorator = ["sqlalchemy.ext.hybrid.hybrid_property", "sqlalchemy.ext.hybrid.hybrid_method"] }

    [[tool.ordnung.class.overrides]]
    name = "sqlalchemy"
    match = { base = ["sqlalchemy.orm.DeclarativeBase", "sqlalchemy.orm.DeclarativeBaseNoMeta", "Base", "*.Base"] }
    group-order = [
        "docstring",
        "dunder-variable",
        "constant",
        "field",
        "nested-class",
        "hybrids",
        "classmethod",
        "abstract-method",
        "property",
        "method",
        "dunder-method",
        "staticmethod",
        "*",
    ]
    plain-assignments = "field"
    ```

??? example "`unittest`"

    ```toml
    [tool.ordnung.class.groups]
    class-setup = { kind = ["method"], name = ["setUpClass", "tearDownClass", "setUpTestData", "addClassCleanup"] }
    setup = { kind = ["method"], name = ["setup*", "teardown*", "setUp*", "tearDown*", "asyncSetUp", "asyncTearDown"] }

    [[tool.ordnung.class.overrides]]
    name = "unittest"
    match = { base = ["unittest.TestCase", "unittest.IsolatedAsyncioTestCase", "django.test.TestCase", "django.test.SimpleTestCase", "django.test.TransactionTestCase"] }
    group-order = ["docstring", "class-variable", "field", "class-setup", "setup", "test", "*"]
    ```

## See also

- [Presets](../presets.md): the order of every other class.
- [Groups of your own](groups.md): `factories` and the like, for an order of some classes.
- [Some files](some-files.md): other settings for the files of some patterns.
