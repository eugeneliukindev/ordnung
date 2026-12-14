---
social:
  cards_layout_options:
    title: Members in the order you choose, code that still runs
---

<div class="ordnung-hero" markdown>

![ordnung](images/logo.svg){ .ordnung-hero__logo width="148" height="148" }

# ordnung

<p class="ordnung-hero__tagline">Puts the members of Python modules and classes in the order you choose.</p>

[![Tests](https://github.com/eugeneliukindev/ordnung/actions/workflows/test.yml/badge.svg)](https://github.com/eugeneliukindev/ordnung/actions/workflows/test.yml)
[![Docs](https://github.com/eugeneliukindev/ordnung/actions/workflows/docs.yml/badge.svg)](https://github.com/eugeneliukindev/ordnung/actions/workflows/docs.yml)
[![PyPI version](https://img.shields.io/pypi/v/ordnung?logo=pypi&logoColor=white&color=2b5b84)](https://pypi.org/project/ordnung/)
[![PyPI downloads](https://img.shields.io/pypi/dm/ordnung?color=2b5b84)](https://pypistats.org/packages/ordnung)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-2b5b84?logo=python&logoColor=white)](https://www.python.org)
[![Checked with mypy](https://www.mypy-lang.org/static/mypy_badge.svg)](https://mypy-lang.org)
[![Checked with basedpyright](https://img.shields.io/endpoint?url=https://docs.basedpyright.com/latest/badge.json)](https://docs.basedpyright.com)
[![Lint: ruff](https://img.shields.io/badge/lint-ruff-2b5b84?logo=ruff&logoColor=white)](https://docs.astral.sh/ruff)
[![License: MIT](https://img.shields.io/badge/license-MIT-f7b500)](https://opensource.org/license/mit)

```sh
pip install ordnung
```

[Get started](getting-started.md){ .md-button .md-button--primary }
[How it works](guide/how-it-works.md){ .md-button }

</div>

![A class out of order: its fields, its classmethod and its property move one by one above its methods, each marked with its group](images/reorder.gif)

!!! abstract "TL;DR"

    - A linter that reports members out of order, and a formatter that puts them in order: `ordnung check`,
      `ordnung format`.
    - Works with no config: install it and run `ordnung check`.
    - The order is yours: groups, their order, where private members go, orders for some classes and some files.
    - It never breaks the code: what a member depends on as the module is imported stays above it.
    - Three presets to start from; `ordnung` is the default and our recommendation.

=== "Before"

    ```python
    def load(path):
        return Settings.parse(path)


    class Settings:
        def describe(self):
            return f"{self.name}"

        @classmethod
        def parse(cls, path):
            return cls(path, TIMEOUT)

        def __init__(self, name, timeout):
            self.name = name
            self.timeout = timeout


    TIMEOUT = 30
    ```

=== "After `ordnung format`"

    ```python
    TIMEOUT = 30


    class Settings:
        def __init__(self, name, timeout):
            self.name = name
            self.timeout = timeout

        @classmethod
        def parse(cls, path):
            return cls(path, TIMEOUT)

        def describe(self):
            return f"{self.name}"


    def load(path):
        return Settings.parse(path)
    ```

ordnung moves whole members and changes nothing inside them.

## Where next

| | |
| --- | --- |
| [Installation](installation.md) | pip, uv, with a formatter |
| [Getting started](getting-started.md) | the commands, pre-commit |
| [How it works](guide/how-it-works.md) | members, groups, the order |
| [Presets](presets.md) | whole orders ready to take |
| [Reference](reference/keys.md) | every key, every group, every command |
