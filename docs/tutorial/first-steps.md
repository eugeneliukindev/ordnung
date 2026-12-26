# Tutorial

Check an order model, set a convention for services and apply a different rule to tests.
You will finish with a working project and one command you can use in CI.

## Check one file

[Install ordnung](../installation.md). Work in a new directory outside an existing project.
The commands below assume the executable is on your `PATH`.

Copy **Before** to `orders.py`. Leave the file unchanged until the first preview.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-first/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="10 11"
    --8<-- "docs-first/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-first/change.diff"
    ```

```sh { .copy }
ordnung check --output-format concise orders.py
```

```console title="Terminal output"
orders.py:6:5: ORD002 method `total` must come after attribute `quantity`
Found 1 error.
[*] 1 fixable with `ordnung check --fix`.
```

`6:5` points to `def total`. [ORD002](../reference/diagnostics.md#ord002) means
a class member is out of order. To review the proposed edit, run

```sh { .copy }
ordnung format --diff --quiet orders.py
```

Compare your output with **Diff**. The check and the preview both exit with code 1
because an edit is needed. Neither changes the file.

## Explain the move

```sh { .copy }
ordnung groups orders.py
```

```text
orders.py
  module
     1  import     dataclasses
     5  class      Order
  class Order (order dataclass)
     6  method     total
     9  attribute  number
    10  attribute  price
    11  attribute  quantity
```

The rows follow the source. The dataclass order groups the fields under `attribute`.
That group precedes `method`, so `total` moves below all three fields.
Apply the change and compare the file with **After**.

```sh { .copy }
ordnung format orders.py
ordnung check orders.py
```

The check now exits with code 0.

## Set a convention for services

Keep `orders.py`. Copy **Before** to `services.py` in the same directory.
The default order leaves both public methods in place. Your team wants `submit`
at the top of every service. **After** shows the result with the rule below.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="services.py" }
    --8<-- "docs-service/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="services.py" hl_lines="2 3 4 5"
    --8<-- "docs-service/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff services.py"
    --8<-- "docs-service/change.diff"
    ```

Save `ordnung.toml` next to the Python files. This tutorial uses that name throughout.
See [Configuration files](configuration.md) for `.ordnung.toml` and `pyproject.toml`.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-service/ordnung.toml"
```

The [rule](../reference/configuration.md#rules) selects classes whose names end in `Service`.
The [named order](../reference/configuration.md#named-orders) puts
`submit` before other methods. The `...` entry retains the remaining default groups.

```sh { .copy }
ordnung format --diff services.py orders.py
```

Compare the preview with **Diff**. Only `services.py` should change.
Leave the edit unapplied for the final project check.

## Apply pytest rules only to tests

Create a directory called `tests`. Copy **Before** to `tests/test_orders.py`.
Our goal is to put setup above the tests that depend on it.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="tests/test_orders.py" }
    --8<-- "docs-shop-test/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="tests/test_orders.py" hl_lines="6 7"
    --8<-- "docs-shop-test/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff tests/test_orders.py"
    --8<-- "docs-shop-test/change.diff"
    ```

Append the following block to the existing `ordnung.toml`. The [file override](../reference/configuration.md#overrides)
keeps [pytest recognition](../examples/pytest.md#detection) out of production code.

```toml { .copy }
[[overrides]]
files = ["tests/**"]
class.builtin = ["...", "pytest"]
```

```sh { .copy }
ordnung groups tests/test_orders.py
```

Look for `order pytest`. After formatting, `setup_method` will appear above `test_submit`.

## Check the whole project

Review the two pending edits. Expect `submit` above `validate` in the service and
`setup_method` above `test_submit` in the test. The model should stay unchanged.

```sh { .copy }
ordnung format --diff .
```

Apply both changes and check the result.

```sh { .copy }
ordnung format .
ordnung check .
```

The check should pass. If pytest is installed, run `python -m pytest` from the project root.
The order total is still 60. Use [the same check in CI](../integrations/ci.md) to catch
future changes without rewriting files.
