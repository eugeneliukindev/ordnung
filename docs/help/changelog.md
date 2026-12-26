# Changelog

Check `ordnung version` before upgrading. The [migration guide](../advanced/migration.md)
maps old keys and group names to their replacements.

## 0.6

- [Configuration keys](../advanced/migration.md) changed. Replace `group-order` with `order`.
- [Named orders and class rules](../advanced/orders.md) let several matches share the same layout.
- [Attributes and fields](../tutorial/order.md#attributes-and-fields) can share one position or use separate groups.
- The [default preset](../examples/index.md#built-in-class-orders) now enables nine class orders.
  SQLAlchemy and pytest remain opt-in.
- New named orders cover dataclasses, attrs, msgspec, SQLModel and Django REST framework.
  [Framework groups](../reference/framework-groups.md) lists the groups specific to each order.

Preview `ordnung format --diff .` after updating the configuration. The default order also changed.

## Earlier versions

Find published changes and release dates in the
[GitHub releases](https://github.com/eugeneliukindev/ordnung/releases).
