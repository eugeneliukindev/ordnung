# pytest

Group fixtures and test setup before test methods.

[Changed in 0.6](../advanced/migration.md#update-group-names){ .availability } **Disabled by default**

## Detection

The `pytest` order matches class names starting with `Test`. A fixture decorator alone
does not select the class order.

## Configuration

Enable `pytest` alongside the default orders. Keep this setting for both examples.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    builtin = ["...", "pytest"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    builtin = ["...", "pytest"]
    ```

## Default order

Use `class.orders.pytest.order` to change this sequence.

```toml title="Default order"
order = [
    "docstring", "attribute", "fixture", "class-setup", "class-teardown",
    "setup", "teardown", "test", "*",
]
```

## Groups

<div class="reference-lookup" markdown>

| Group or selector | Matches | Example |
| --- | --- | --- |
| `fixture` | pytest or pytest-asyncio fixture decorator | `@pytest.fixture` |
| `class-setup` | Class setup method | `def setup_class(cls)` |
| `class-teardown` | Class cleanup method | `def teardown_class(cls)` |
| `setup` | Per-test setup | `def setup_method(self)` |
| `teardown` | Per-test cleanup | `def teardown_method(self)` |
| `test` | Method name matching `test*` | `def test_total(self)` |

</div>

## Formatting example

`setup_method` moves above `test_total`. The order of execution is still determined by pytest.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="test_orders.py" }
    --8<-- "docs-pytest/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="test_orders.py" hl_lines="2 3 4"
    --8<-- "docs-pytest/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff test_orders.py"
    --8<-- "docs-pytest/change.diff"
    ```

Copy **Before** to `test_orders.py` and preview the change.

```sh { .copy }
ordnung format --diff test_orders.py
```

## Complete annotated example

Save this example as `test_orders.py`. The comments show the group selected for each declaration.

```python { .copy }
import pytest


class TestOrder:  # class - uses the pytest order
    """Tests with pytest."""  # docstring - describes the pytest class

    label = "orders"  # attribute - class setting

    @pytest.fixture
    def order(self): ...  # fixture - provides an order to tests

    @classmethod
    def setup_class(cls): ...  # class-setup - prepares shared data

    @classmethod
    def teardown_class(cls): ...  # class-teardown - cleans up shared data

    def setup_method(self): ...  # setup - runs before a test method

    def teardown_method(self): ...  # teardown - cleans up after a test method

    def test_total(self, order): ...  # test - a pytest test method

    def make_order(self): ...  # * - other helpers
```

```sh { .copy }
ordnung groups test_orders.py
```

Look for `order pytest` on the class line. The report lists declarations in source order.

## Limitations

The name pattern also matches application classes like `TestReport`.
[Restrict the order to test files](../advanced/files.md) to avoid accidental matches.
If `TestOrder` inherits from `unittest.TestCase`, the first enabled match wins.
Module-level tests and fixtures use [module groups](module.md#function).

## Related settings

- [`class.builtin`](../reference/configuration.md#builtin) controls automatic selection.
- [`class.orders.pytest`](../reference/configuration.md#named-orders) customizes this layout.
- [`class.rules`](../advanced/orders.md#choose-integrations) selects it for other classes.
