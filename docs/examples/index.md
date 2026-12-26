# Frameworks

Choose a framework below to check how ordnung detects it, which groups it uses
and what changes during formatting. If you already know a group name, search
[Framework groups](../reference/framework-groups.md).

For plain Python, see [Module groups](module.md#group-lookup) or [Class groups](class.md#group-lookup).

## Built-in class orders

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability }

After [explicit rules](../advanced/orders.md#choose-integrations), the `ordnung` preset tries
the enabled entries from top to bottom. SQLAlchemy and pytest are opt-in because `Base`
and `Test*` can match unrelated classes. The `minimal` and `cce` presets start with no automatic matches.

<div class="reference-lookup" markdown>

| Framework | Default | What selects the order | What to look for |
| --- | --- | --- | --- |
| [Enum](enum.md) | Enabled | Enum class | Special names and enum members |
| [unittest](unittest.md) | Enabled | Test case base class | Class setup, per-test setup and tests |
| [Pydantic](pydantic.md) | Enabled | Model or settings base class | Configuration, fields, validators and serializers |
| [Django](django.md) | Enabled | Model base class | Fields, managers, `Meta` and model hooks |
| [Django REST framework](drf.md) | Enabled | Serializer base | Validation, creation and updates |
| [attrs](attrs.md) | Enabled | attrs decorator | Initialization hooks, validators and defaults |
| [Dataclasses](dataclass.md) | Enabled | Standard or Pydantic dataclass decorator | Fields and initialization |
| [msgspec](msgspec.md) | Enabled | Struct base | Fields and post-initialization |
| [SQLModel](sqlmodel.md) | Enabled | SQLModel base | Relationships and Pydantic hooks |
| [SQLAlchemy](sqlalchemy.md) | Opt-in | Declarative base, `Base` or mapping decorator | Table settings, mapped columns and hybrids |
| [pytest](pytest.md) | Opt-in | Class named `Test*` | Fixtures, setup and tests |

</div>

If a class matches more than one order, use `ordnung groups` to check which one won.
[Follow a class that matches both pytest and Enum](../advanced/orders.md#when-two-orders-match).

## Try an example

Save **Before** in an empty directory. For SQLAlchemy or pytest, use the configuration
on that framework's page. Run `ordnung groups FILE` to inspect the result.
Ordnung reads source without importing it, so you can try the examples without installing the frameworks.
