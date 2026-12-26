# First steps

Try ordnung on one Python file in an empty directory. You need Python 3.12 through 3.15.
Use an interpreter that can parse the syntax in your files.

!!! note "Configuration version"

    These pages describe version 0.6. Check `ordnung version` before copying settings.
    To try this checkout before publication, run `uv tool install .` from the repository root.

=== "uv"

    ```sh
    uv tool install ordnung
    ```

=== "pip"

    ```sh
    python -m pip install ordnung
    ```

=== "Project dependency"

    ```sh
    uv add --dev ordnung
    ```

    Run commands with `uv run ordnung` inside this project.

## Preview a change

Save this as `orders.py`.

```python
class Order:
    def total(self):
        return self.price * self.quantity

    price: int
    quantity: int
```

```sh
ordnung check --diff orders.py
```

The diff moves both attributes above `total`. A preview exits with code 1 when a file
would change. Your file is still untouched.

## Understand the result

```sh
ordnung groups orders.py
```

```text
orders.py
  module
     1  class      Order
  class Order
     2  method     total
     5  attribute  price
     6  attribute  quantity
```

The rows follow the source file. Each shows the line number, selected group and member.
Here `price` and `quantity` are [ordinary attributes](order.md#attributes-and-fields).
The default class order puts attributes first. If something has to stay in place,
the same command explains what holds it there.

## Apply and verify

```sh
ordnung format orders.py
ordnung check orders.py
```

The check now exits with code 0. Open the file to see the result.

```python
class Order:
    price: int
    quantity: int

    def total(self):
        return self.price * self.quantity
```

Run `ordnung check --diff src` to preview a whole directory. To change where a member goes,
[configure the project](configuration.md).
