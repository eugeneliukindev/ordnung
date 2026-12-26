<p align="center">
  <img src="https://raw.githubusercontent.com/eugeneliukindev/ordnung/main/docs/images/logo.svg" alt="ordnung" width="160">
</p>

<h1 align="center">ordnung</h1>

<p align="center"><b>Puts the members of Python modules and classes in the order you choose.</b></p>

<p align="center">
  <a href="https://github.com/eugeneliukindev/ordnung/actions/workflows/test.yml"><img src="https://github.com/eugeneliukindev/ordnung/actions/workflows/test.yml/badge.svg" alt="Tests"></a>
  <a href="https://eugeneliukindev.github.io/ordnung/"><img src="https://github.com/eugeneliukindev/ordnung/actions/workflows/docs.yml/badge.svg" alt="Docs"></a>
  <a href="https://pypi.org/project/ordnung/"><img src="https://img.shields.io/pypi/v/ordnung?logo=pypi&logoColor=white&color=2b5b84" alt="PyPI version"></a>
  <a href="https://pypistats.org/packages/ordnung"><img src="https://img.shields.io/pypi/dm/ordnung?color=2b5b84" alt="PyPI downloads"></a>
  <a href="https://www.python.org"><img src="https://img.shields.io/badge/python-3.12%2B-2b5b84?logo=python&logoColor=white" alt="Python 3.12+"></a>
  <a href="https://mypy-lang.org"><img src="https://www.mypy-lang.org/static/mypy_badge.svg" alt="Checked with mypy"></a>
  <a href="https://docs.basedpyright.com"><img src="https://img.shields.io/endpoint?url=https://docs.basedpyright.com/latest/badge.json" alt="Checked with basedpyright"></a>
  <a href="https://docs.astral.sh/ruff"><img src="https://img.shields.io/badge/lint-ruff-2b5b84?logo=ruff&logoColor=white" alt="Lint: ruff"></a>
  <a href="https://opensource.org/license/mit"><img src="https://img.shields.io/badge/license-MIT-f7b500" alt="License: MIT"></a>
</p>

ordnung groups Python declarations and puts them in the order you choose. For example, it can move
a method below the attributes it uses while keeping dataclass fields in declaration order.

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

## Quick start

These examples use ordnung 0.6. Run `ordnung version` to check your installation.
To try the code in this checkout, run `uv run ordnung` from the repository root.

```sh
python -m pip install ordnung
ordnung check --diff src
ordnung groups src/models.py
ordnung format src
```

`check --diff` previews the change. `groups` shows which rule matched each member
and why some declarations stay in place. `format` writes the result.
[Review the safety limits](docs/advanced/safety.md) before applying it across a project.

## Configure

In `pyproject.toml`, enable additional integrations or route specific classes to a named order.

```toml
[tool.ordnung.class]
builtin = ["...", "sqlalchemy", "pytest"]

[tool.ordnung.class.orders.service]
order = ["docstring", "attribute", "name:__init__", "name:__call__", "..."]

[[tool.ordnung.class.rules]]
match = { name = ["*Service", "*UseCase"] }
use = "service"
```

## Documentation

- [First steps](docs/tutorial/first-steps.md)
- [Attributes, fields and class variables](docs/tutorial/order.md#attributes-and-fields)
- [Examples by scope and framework](docs/examples/index.md)
- [Full configuration](docs/reference/configuration.md#full-example)
- [Upgrade from 0.5](docs/advanced/migration.md)
- [CLI reference](docs/reference/cli.md)
- [Contributing](CONTRIBUTING.md)

## Development

```sh
just install
just check
just test
just docs
```
