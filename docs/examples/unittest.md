# unittest

The `ordnung` preset recognizes `OrderCase` by its `TestCase` base. Compare `setUpClass`,
which prepares the class once, with `setUp`, which runs before each test.

Save the Python example as `test_orders.py`. Run `ordnung groups test_orders.py` and look for
`class OrderCase (order unittest)`.

```python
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

See the [matching rules](../advanced/orders.md#choose-integrations) or [compare all examples](index.md).
