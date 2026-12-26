# Examples

Choose the scope you want to inspect. Each Python example uses inline comments to show the group
selected by `ordnung groups` and the reason it matches.

| Scope | What to look for |
| --- | --- |
| [Module](module.md) | Imports, loggers, types, constants, aliases, classes and functions |
| [Class](class.md) | Fields, class variables, private names, methods and special methods |

The two examples use detailed configurations to show every subgroup. For the default order,
see [first steps](../tutorial/first-steps.md).

## Built-in class orders

After [explicit rules](../advanced/orders.md#choose-integrations), the `ordnung` preset checks the first
nine entries below in order. Dataclasses and msgspec structs inherit `class.order` by default.
Other integrations supply a separate order. SQLAlchemy and pytest are opt-in because `Base`
and `Test*` can match unrelated classes.

| Example | What selects the order | What to look for |
| --- | --- | --- |
| [Enum](enum.md) | Enum class | Special names and enum members |
| [unittest](unittest.md) | Test case base class | Class setup, per-test setup and tests |
| [Pydantic](pydantic.md) | Model or settings base class | Configuration, fields, validators and serializers |
| [Django](django.md) | Model base class | Fields, managers, `Meta` and model hooks |
| [Django REST framework](drf.md) | Serializer base | Validation, creation and updates |
| [attrs](attrs.md) | attrs decorator | Initialization hooks, validators and defaults |
| [Dataclasses](dataclass.md) | Standard or Pydantic dataclass decorator | Fields and initialization |
| [msgspec](msgspec.md) | Struct base | Fields and post-initialization |
| [SQLModel](sqlmodel.md) | SQLModel base | Relationships and Pydantic hooks |
| [SQLAlchemy](sqlalchemy.md) | Declarative base, `Base` or mapping decorator | Table settings, mapped columns and hybrids |
| [pytest](pytest.md) | Class named `Test*` | Fixtures, setup and tests |

## Try an example

Save the Python block in an empty directory. If the page provides `ordnung.toml`, save it beside
the Python file. Run the command shown on the page. The examples illustrate how ordnung reads
source code. It does not import the file, so you can inspect the groups without installing the frameworks.
