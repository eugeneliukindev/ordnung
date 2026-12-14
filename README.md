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

isort puts the imports in order; ordnung puts everything else in order: the members of a module and of each of its
classes. It reports what is out of place, moves it where its group goes, and never moves a member above what it
depends on.

<p align="center">
  <img src="https://raw.githubusercontent.com/eugeneliukindev/ordnung/main/docs/images/reorder.gif"
    alt="A class out of order: its fields, its classmethod and its property move one by one above its methods, each marked with its group"
    width="820">
</p>

## TL;DR

- A linter that reports the members of modules and classes out of order, and a formatter that puts them in order.
- Works with no config: install it and run `ordnung check`.
- The order is yours: groups, their order, where private members go, how a group is sorted, orders for some classes
  and some files.
- It never breaks the code: what a member depends on as the module is imported stays above it.
- Groups for what Python code holds: properties, special methods, enums, fixtures and tests, loggers, web apps and
  their endpoints, and more.
- Three presets to start from; `ordnung`, the default, is the one we recommend.

## What it does

A module out of order: the entry point on top, methods above the fields of their class, a private helper in the
middle, the enum and the constants at the bottom. It does not even import: `Order` reads `DEFAULT_STATUS` before it
is defined.

```python
"""Orders of a small shop."""

import enum
from dataclasses import dataclass, field


def main() -> None:
    order = Order.empty()
    order.add(Item("tea", 300))
    print(order)


def _cents(amount: int) -> str:
    return f"{amount / 100:.2f}"


@dataclass
class Order:
    def add(self, item: "Item") -> None:
        self._check(item)
        self.items.append(item)

    def __repr__(self) -> str:
        return f"Order({_cents(self.total)}, {self.status.value})"

    def _check(self, item: "Item") -> None:
        if len(self.items) >= MAX_ITEMS:
            raise ValueError(item)

    @property
    def total(self) -> int:
        return sum(item.price for item in self.items)

    @classmethod
    def empty(cls) -> "Order":
        return cls()

    items: list["Item"] = field(default_factory=list)
    status: "Status" = DEFAULT_STATUS


@dataclass
class Item:
    name: str
    price: int


class Status(enum.Enum):
    NEW = "new"
    PAID = "paid"


MAX_ITEMS = 100
DEFAULT_STATUS = Status.NEW


if __name__ == "__main__":
    main()
```

`ordnung check` names each member out of place:

```text
$ ordnung check --output-format concise
shop.py:18:1: ORD001 class `Order` must come after constant `DEFAULT_STATUS`
shop.py:31:5: ORD002 property `total` must come after classmethod `empty`
shop.py:35:5: ORD002 classmethod `empty` must come after field `status`
shop.py:38:5: ORD002 field `items` must come first
shop.py:39:5: ORD002 field `status` must come after field `items`
shop.py:43:1: ORD001 class `Item` must come after class `Order`
shop.py:48:1: ORD001 enum `Status` must come after constant `MAX_ITEMS`
shop.py:53:1: ORD001 constant `MAX_ITEMS` must come after import `dataclasses`
shop.py:54:1: ORD001 constant `DEFAULT_STATUS` must come after enum `Status`
Found 9 errors.
[*] 9 fixable with `ordnung check --fix`.
```

`ordnung format` puts it in order, and the module runs:

```python
"""Orders of a small shop."""

import enum
from dataclasses import dataclass, field


MAX_ITEMS = 100


class Status(enum.Enum):
    NEW = "new"
    PAID = "paid"


DEFAULT_STATUS = Status.NEW


@dataclass
class Order:
    items: list["Item"] = field(default_factory=list)
    status: "Status" = DEFAULT_STATUS

    @classmethod
    def empty(cls) -> "Order":
        return cls()

    @property
    def total(self) -> int:
        return sum(item.price for item in self.items)

    def add(self, item: "Item") -> None:
        self._check(item)
        self.items.append(item)

    def __repr__(self) -> str:
        return f"Order({_cents(self.total)}, {self.status.value})"

    def _check(self, item: "Item") -> None:
        if len(self.items) >= MAX_ITEMS:
            raise ValueError(item)


@dataclass
class Item:
    name: str
    price: int


def main() -> None:
    order = Order.empty()
    order.add(Item("tea", 300))
    print(order)


def _cents(amount: int) -> str:
    return f"{amount / 100:.2f}"


if __name__ == "__main__":
    main()
```

- The module: constants, the enum, the classes, the public functions, the private ones, the main block.
- A class: its fields, how it is made, its properties, its methods, its special methods, its private methods.
- `DEFAULT_STATUS` is a constant, and constants come first, but it depends on `Status` as the module is imported: it stays
  right below it. ordnung moves whole members and changes nothing inside them.

## Tested on real code

On every pull request, CI reorders copies of attrs, click, flask, httpx, jinja2, pydantic, requests, rich, sqlalchemy
and starlette with each of the three presets, and fails unless every module that imported before still imports and a
second run changes nothing. With the default preset that is 615 files, 431 of them reordered and 4 837 members moved,
as of the versions of December 2026.

Beyond CI, 67 projects, Django, langchain, langgraph, home-assistant and transformers among them, were reordered
with each preset, and the test suites of 17 of them ended the same before and after: see
[the list](https://eugeneliukindev.github.io/ordnung/reference/safety/#tested-on-real-code).

## Compared to

| | ordnung | [ssort](https://github.com/bwhmather/ssort) | [flake8-class-attributes-order](https://github.com/best-doctor/flake8-class-attributes-order) |
| --- | --- | --- | --- |
| Reports what is out of order | yes | yes, with `--check` | yes |
| Puts it in order | yes | yes | no, it reports |
| The order is yours: groups, presets, overrides | yes | no, one order by design | yes, `class_attributes_order` |
| The members of a module, by group | yes | by dependency only | no, classes only |
| Keeps what a member depends on at import above it | yes | yes | moves nothing |

## Install

```sh
pip install ordnung
uv tool install ordnung
pip install "ordnung[ruff]"   # with ruff, to format each file ordnung changes; or ordnung[black]
```

## Use

```sh
ordnung check            # report the members out of order
ordnung check --fix      # reorder them
ordnung format           # reorder, and say how many files changed
ordnung groups app.py    # the group of each member, and what keeps it in place
```

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/eugeneliukindev/ordnung
    rev: v0.5.0
    hooks:
      - id: ordnung-format    # or ordnung-check, which only reports
```

## Configure

```toml
[tool.ordnung]
preset = "ordnung"     # the order to start from
sort = "calls"         # inside a group, each member above what it calls
formatter = "ruff"     # format each file ordnung changes

[tool.ordnung.class]
group-order = ["...", "deprecated"]   # the order of the preset, then deprecated methods last
```

## Documentation

**[eugeneliukindev.github.io/ordnung](https://eugeneliukindev.github.io/ordnung/)**: how it works, every key, the
presets, the built-in groups and the commands. Every key in one config:
[a full config](https://eugeneliukindev.github.io/ordnung/reference/keys/#a-full-config).

## Development

```sh
just install   # every dependency group
just check     # the linters, the type checkers and the dependencies
just test      # every test, with coverage
just docs      # the documentation, in strict mode
```
