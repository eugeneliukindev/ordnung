# Some files

## Config

```toml
[tool.ordnung]
extend-exclude = ["migrations"]

[[tool.ordnung.overrides]]
files = ["scripts/**"]
module.group-order = ["import", "function", "*", "main-block"]

[[tool.ordnung.overrides]]
files = ["tests/**"]
sort = "name"
class.builtin = ["pytest"]
```

## Overrides

`[[tool.ordnung.overrides]]` sets other settings for the files its patterns match. It is a list: when several match a
file, the later one wins.

| Key | Value | Over the config |
| --- | --- | --- |
| `files` | patterns of `.gitignore`, from the directory of the config | |
| [`sort`](group-order.md#sort), [`extend-safe-decorators`](keep-in-place.md#safe-decorators), [`extend-registering-bases`](keep-in-place.md#registering-bases) | as in `[tool.ordnung]` | replace |
| `module` | [`group-order`](group-order.md), [`groups`](groups.md) | `groups` add; the others replace |
| `class` | the same, and [`builtin`, `overrides`](some-classes.md) | `groups` add; the others replace |

## Files left out

```toml
[tool.ordnung]
extend-exclude = ["migrations"]   # adds to exclude
respect-gitignore = true          # the default: what .gitignore files ignore is left out too
```

| Key | Value | Default |
| --- | --- | --- |
| `exclude` | patterns of `.gitignore`, from the directory of the config; replaces the default list | the tools, caches and environments of a project, below |
| `extend-exclude` | more patterns, added to `exclude` | `[]` |
| `respect-gitignore` | whether what `.gitignore` files ignore is left out | `true` |

??? note "The default `exclude`"

    The list left out by default:

    ```toml
    exclude = [
        ".bzr", ".direnv", ".eggs", ".git", ".git-rewrite", ".hg", ".ipynb_checkpoints", ".mypy_cache", ".nox",
        ".pants.d", ".pyenv", ".pytest_cache", ".pytype", ".ruff_cache", ".svn", ".tox", ".venv", ".vscode",
        "__pypackages__", "_build", "buck-out", "build", "dist", "node_modules", "site-packages", "venv",
    ]
    ```

The `.gitignore` files count from the directory of the config down: one at its root, and one in each directory below
it. ordnung reads `.py` and `.pyi` files. `--exclude`, `--extend-exclude` and `--force-exclude` on
[the command line](../reference/commands.md) set the same for one run.

## See also

- [Keep in place](keep-in-place.md): the comments that keep code in place.
- [Some classes](some-classes.md): an order for the classes a `match` matches.
- [Keys](../reference/keys.md): every key and its default.
