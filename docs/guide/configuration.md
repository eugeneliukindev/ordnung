# The config

ordnung reads its settings from `pyproject.toml` or from a file of its own.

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

## Mistakes

A mistake in the config stops the run with exit code 2 and names the key:

```text
Error: pyproject.toml: tool.ordnung.module.group-order: no group `nope`: neither a built-in group of a module nor one of module.groups
```

## See also

- [Keys](../reference/keys.md): every key, its default, and where it is told.
- [Some files](some-files.md): other settings for some files.
