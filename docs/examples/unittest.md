# unittest

Place class setup, per-test hooks and test methods in separate groups.

[Changed in 0.6](../advanced/migration.md#review-automatic-matches){ .availability } **Enabled by default**

## Detection

The order recognizes `unittest.TestCase` and `unittest.IsolatedAsyncioTestCase`.
Django's `TestCase`, `SimpleTestCase` and `TransactionTestCase` from `django.test` also match.

## Configuration

The `ordnung` preset already includes `"unittest"`. If you set `class.builtin` yourself,
keep `"..."` to inherit the defaults or list `"unittest"` explicitly.

## Default order

Use `class.orders.unittest.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "class-variable", "attribute", "class-setup", "class-teardown",
    "setup", "teardown", "test", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `class-setup` | `setUpClass` or Django's `setUpTestData` | `def setUpClass(cls)` |
| `class-teardown` | Class cleanup | `def tearDownClass(cls)` |
| `setup` | `setUp` or `asyncSetUp` | `async def asyncSetUp(self)` |
| `teardown` | `tearDown` or `asyncTearDown` | `def tearDown(self)` |
| `test` | Method name matching `test*` | `def test_total(self)` |

</div>

## Formatting example

`setUp` moves above the test that reads its data. Execution still follows the unittest lifecycle.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="test_orders.py" }
    --8<-- "docs-unittest/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="test_orders.py" hl_lines="5 6 7"
    --8<-- "docs-unittest/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff test_orders.py"
    --8<-- "docs-unittest/change.diff"
    ```

Copy **Before** to `test_orders.py` and preview the change.

```sh { .copy }
ordnung format --diff test_orders.py
```

## Complete annotated example

Save this example as `test_orders.py`. The comments show the group selected for each declaration.

```python { .copy }
from typing import ClassVar
from unittest import TestCase


class OrderCase(TestCase):  # class - uses the unittest order
    """Tests with unittest."""  # docstring - describes the test case

    label: ClassVar[str] = "orders"  # class-variable - shared by the test case

    number: int  # attribute - instance data for a test

    @classmethod
    def setUpClass(cls): ...  # class-setup - prepares the whole class

    @classmethod
    def tearDownClass(cls): ...  # class-teardown - releases shared resources

    def setUp(self): ...  # setup - prepares one test

    def tearDown(self): ...  # teardown - releases resources after each test

    def test_submit(self): ...  # test - a unittest test method

    def make_order(self): ...  # * - other helpers
```

```sh { .copy }
ordnung groups test_orders.py
```

Look for `order unittest` on the class line. The report lists declarations in source order.

## Limitations

The names are case-sensitive. The pytest-style `setup_method` does not match `setUp`.
A test case named `TestOrder` can also match [pytest](pytest.md). Check the
[selection order](../advanced/orders.md#when-two-orders-match) if both are enabled.

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.unittest`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
