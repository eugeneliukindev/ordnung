---
title: ordnung
---

<div class="ordnung-hero" markdown>

![ordnung](images/logo.svg){ .ordnung-hero__logo width="148" height="148" }

# ordnung

<p class="ordnung-hero__tagline">Put Python module and class members in a predictable order.</p>

[Try it on one file](tutorial/first-steps.md){ .md-button .md-button--primary }
[Explore the examples](examples/index.md){ .md-button }

</div>

The default order puts class attributes above methods. Preview the change with
`ordnung check --diff orders.py`.

```diff
 class Order:
+    price: int
+    quantity: int
+
     def total(self):
         return self.price * self.quantity
-
-    price: int
-    quantity: int
```

Run `ordnung groups orders.py` to see how each member was classified.
Use `ordnung format orders.py` to apply the change.

## Choose a starting point

- **New project** - [Use the default preset](reference/presets.md) without a configuration file.
- **Existing convention** - [Change a few groups](tutorial/order.md) and keep the rest of the preset.
- **Class declarations** - [Compare ordinary attributes, model fields and class variables](tutorial/order.md#attributes-and-fields).
- **Framework models** - [Choose an integration](examples/index.md#built-in-class-orders) or
  [match your own base class](advanced/orders.md).
- **Existing installation** - [Migrate from 0.5](advanced/migration.md) before upgrading.

ordnung reads Python source without importing your project. It preserves field order and
import-time dependencies it can identify. Review the [safety limits](advanced/safety.md) before a project-wide change.
