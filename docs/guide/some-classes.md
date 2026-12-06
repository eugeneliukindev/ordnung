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
| `match` | yes | the classes: `kind` (groups of a module, such as `enum`), `name`, `base`, `decorator`; `{}` fits all |
| `group-order` | yes | [the order of the groups](group-order.md) of a class, of [`class.groups`](groups.md) among them |
| `name` | no | how `ordnung groups` names it; `class.overrides[<index>]` when left out |
| `plain-assignments` | no | an assignment with no annotation is a `"class-variable"` (default) or a `"field"`, as in Django |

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

A class takes the first order that fits:

1. `class.overrides`, in the order written;
2. `class.builtin`, in the order listed;
3. `class.group-order`.

!!! note

    A base class is followed inside the file only: a model over an abstract model of another module fits by a glob,
    such as `base = ["*Model"]`.

## See also

- [Presets](../presets.md): the order of every other class.
- [Groups of your own](groups.md): `factories` and the like, for an order of some classes.
- [Some files](some-files.md): other settings for the files of some patterns.
