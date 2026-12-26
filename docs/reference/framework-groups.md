# Framework groups

Look up a name to find the order that defines it. For example, `validator` can mean
a Pydantic decorator, a SQLAlchemy hook or a Django REST framework method name.
Select a framework to see the full matching rules and an annotated class.

## Groups local to an order

Use these names in `class.orders.<name>.order`. They are available only in the
corresponding named order. Use the [class reference](../examples/class.md#group-lookup)
for shared groups such as `field`, `fixture` and `test`.

<div class="reference-lookup" data-filter="Filter by group, framework or declaration" markdown>

| Group | Framework | Matches |
| --- | --- | --- |
| `class-setup` | [pytest](../examples/pytest.md#groups) | `setup_class` |
| `class-setup` | [unittest](../examples/unittest.md#groups) | `setUpClass`, `setUpTestData` |
| `class-teardown` | [pytest](../examples/pytest.md#groups) | `teardown_class` |
| `class-teardown` | [unittest](../examples/unittest.md#groups) | `tearDownClass` |
| `column` | [SQLAlchemy](../examples/sqlalchemy.md#groups) | Mapped columns and column expressions |
| `computed-field` | [Pydantic](../examples/pydantic.md#groups) | `@computed_field` |
| `computed-field` | [SQLModel](../examples/sqlmodel.md#groups) | `@computed_field` |
| `declared-attribute` | [SQLAlchemy](../examples/sqlalchemy.md#groups) | `@declared_attr` and its variants |
| `default` | [attrs](../examples/attrs.md#groups) | `@field_name.default` |
| `hybrid` | [SQLAlchemy](../examples/sqlalchemy.md#groups) | Hybrid properties, methods and in-place decorators |
| `manager` | [Django](../examples/django.md#groups) | Managers and queryset manager factories |
| `relationship` | [SQLAlchemy](../examples/sqlalchemy.md#groups) | `relationship`, `association_proxy` |
| `relationship` | [SQLModel](../examples/sqlmodel.md#groups) | `Relationship` |
| `serializer` | [Pydantic](../examples/pydantic.md#groups) | `@field_serializer`, `@model_serializer` |
| `serializer` | [SQLModel](../examples/sqlmodel.md#groups) | `@field_serializer`, `@model_serializer` |
| `setup` | [pytest](../examples/pytest.md#groups) | `setup_method` |
| `setup` | [unittest](../examples/unittest.md#groups) | `setUp`, `asyncSetUp` |
| `teardown` | [pytest](../examples/pytest.md#groups) | `teardown_method` |
| `teardown` | [unittest](../examples/unittest.md#groups) | `tearDown`, `asyncTearDown` |
| `validator` | [attrs](../examples/attrs.md#groups) | `@field_name.validator` |
| `validator` | [Django REST framework](../examples/drf.md#groups) | `validate`, `validate_*` |
| `validator` | [Pydantic](../examples/pydantic.md#groups) | Field and model validation decorators |
| `validator` | [SQLAlchemy](../examples/sqlalchemy.md#groups) | `@validates` |
| `validator` | [SQLModel](../examples/sqlmodel.md#groups) | Pydantic validation decorators |

</div>

## Orders that use shared groups

[Dataclasses](../examples/dataclass.md#groups) and [msgspec](../examples/msgspec.md#groups)
recognize fields and inherit `class.order`. [Enum](../examples/enum.md#groups)
uses the shared `enum-member` group and two exact name selectors. A selector such as
`name:_ignore_` matches a declaration by name without defining a new group.

## Change a group's position

Move serializers ahead of validators at the end of the Pydantic order.
The remaining entries keep their relative order.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class.orders.pydantic]
    order = ["...", "serializer", "validator", "computed-field"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class.orders.pydantic]
    order = ["...", "serializer", "validator", "computed-field"]
    ```

Check the class line in `ordnung groups FILE` to confirm which
[named order](../advanced/orders.md#choose-integrations) applies.
