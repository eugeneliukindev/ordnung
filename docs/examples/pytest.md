# pytest

Enable this order to match classes named `Test*`. The fixture supplies data, `setup_method`
prepares each test and `test_total` uses the fixture. The remaining helpers follow the tests.

Save this configuration as `ordnung.toml` beside `test_orders.py`.

```toml
[class]
builtin = ["...", "pytest"]
```

Save the Python example as `test_orders.py`. Run `ordnung groups test_orders.py` and look for
`class TestOrder (order pytest)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
