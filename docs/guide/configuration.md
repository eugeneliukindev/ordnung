# The config

ordnung reads its settings from `pyproject.toml` or from a file of its own.

!!! abstract "TL;DR"

    - No config is needed: ordnung orders by the preset [`ordnung`](../presets.md#ordnung).
    - A config sets only what you change; a key left out keeps [its default](../reference/keys.md#the-default-config).
    - `ordnung check --show-settings FILE` prints the settings a file gets.

## Config

=== "pyproject.toml"

    ```toml
    [tool.ordnung]
    preset = "ordnung"

    [tool.ordnung.class]
    group-order = ["field", "property", "method", "*"]
    ```

=== "ordnung.toml"

    ```toml
    preset = "ordnung"

    [class]
    group-order = ["field", "property", "method", "*"]
    ```

| File | Table |
| --- | --- |
| `pyproject.toml` | `[tool.ordnung]` |
| `ordnung.toml`, `.ordnung.toml` | the same keys, no prefix |

## Rules

- Each file takes the nearest config up its directories. In one directory: `ordnung.toml`, then `.ordnung.toml`,
  then `pyproject.toml`.
- A config below replaces one above; they do not merge.
- `--config PATH` takes one config for every file.
- A key left out keeps its default: see [Keys](../reference/keys.md).

!!! tip

    `ordnung check --show-settings FILE` prints the settings of a file, its preset and overrides laid in.

## `preset`

```toml
[tool.ordnung]
preset = "pep8"   # "ordnung" | "pep8" | "cce"; "ordnung" by default
```

The order to start from, of a module and of a class, with its groups: see [Presets](../presets.md). What you set
yourself goes over it.

## `target-version`

```toml
[tool.ordnung]
target-version = "py314"
```

The oldest Python the code runs on, `py312` to `py315`. From `py314` the annotations of a function are lazy, so they
depend on nothing above it; `from __future__ import annotations` does the same. The annotations of fields always count:
see [What ordnung never moves](../reference/safety.md).

=== "py312"

    ```python
    class _Store:
        pass


    def load() -> _Store:
        return _Store()
    ```

    `-> _Store` is read as `load` is defined, so `load` stays below `_Store`.

=== "py314"

    ```python
    def load() -> _Store:
        return _Store()


    class _Store:
        pass
    ```

    The annotation is read only when asked for, so the function goes above the private class.

!!! note

    Not set, it comes from `requires-python`: the highest bound from below wins; below 3.12, or with none, `py312`.

## Mistakes

A mistake in the config stops the run with exit code 2 and names the key:

```text
Error: pyproject.toml: tool.ordnung.module.group-order: no group `nope`: neither a built-in group of a module nor one of module.groups
```

## See also

- [Keys](../reference/keys.md): every key, its default, and where it is told.
- [Some files](some-files.md): other settings for some files.
