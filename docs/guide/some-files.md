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

`[[tool.ordnung.overrides]]` sets other settings for the files its patterns match. It is a list: when several fit a
file, the later one wins.

| Key | Value | Over the config |
| --- | --- | --- |
| `files` | patterns of `.gitignore`, from the directory of the config | |
| `module` | [`group-order`](group-order.md), [`groups`](groups.md) | `groups` add; the others replace |
| `class` | the same, and [`builtin`, `overrides`](some-classes.md) | `groups` add; the others replace |
| [`sort`](settings.md#sort), [`extend-safe-decorators`](settings.md#safe-decorators) | as in `[tool.ordnung]` | replace |

## Files left out

```toml
[tool.ordnung]
extend-exclude = ["migrations"]   # adds to exclude
respect-gitignore = true          # the default: what .gitignore files ignore is left out too
```

| Key | Value | Default |
| --- | --- | --- |
| `exclude` | patterns of `.gitignore`, from the directory of the config; replaces the default list | the tools, caches and environments ruff leaves out, below |
| `extend-exclude` | more patterns, added to `exclude` | `[]` |
| `respect-gitignore` | whether what `.gitignore` files ignore is left out | `true` |

??? note "The default `exclude`"

    The list ruff leaves out by default:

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

## Comments in the code

```python
# ordnung: skip-file
```

| Comment | What it does |
| --- | --- |
| `# ordnung: skip-file` | leaves the file as it is |
| `# ordnung: off` ... `# ordnung: on` | leaves the lines between as they are; nothing passes them |
| `# ordnung: skip` on the line of a `class` | leaves the members of the class as they are |

## See also

- [Some classes](some-classes.md): an order for the classes a `match` fits.
- [Keys](../reference/keys.md): every key and its default.
