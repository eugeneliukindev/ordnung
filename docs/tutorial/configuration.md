# Configuration files

Ordnung looks for three filenames. Use `pyproject.toml` to keep tool settings together,
or save a standalone file as `ordnung.toml` or `.ordnung.toml`. Both standalone names
use the same TOML, without the `tool.ordnung` prefix.

Choose one tab and save the example in a new directory. It puts regular methods before properties.

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung.class]
    order = ["...", "method", "property"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    [class]
    order = ["...", "method", "property"]
    ```

## Extend or replace

- `"..."` inserts inherited entries here. Entries you listed yourself keep their new positions.
- `"*"` groups members that have no listed match. If omitted, these members go last.
- `"name:main"` selects a name. Patterns such as `"name:create_*"` work too.

For example, `["...", "method", "property"]` extends the preset. An order such as
`["docstring", "attribute", "method", "*"]` replaces it. Use [`module.order`](../reference/configuration.md#order) for top-level
definitions and [`class.order`](../reference/configuration.md#class-order) inside a class. A [named order](../advanced/orders.md)
can take precedence over `class.order`.

## See the effect

Save **Before** as `orders.py` beside your configuration. The default order puts properties first,
so the file would pass without the custom order.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-configuration/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="5 6"
    --8<-- "docs-configuration/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-configuration/change.diff"
    ```

```sh { .copy }
ordnung format --diff orders.py
```

## Find the active configuration

Start in the directory containing the Python file. In each directory, ordnung checks
these names in order and stops at the first match.

1. `ordnung.toml`
2. `.ordnung.toml`
3. `pyproject.toml` with a `[tool.ordnung]` table or a subtable such as `[tool.ordnung.class]`

If none matches, ordnung checks the parent directory. The closest configuration wins.
For example, `tests/.ordnung.toml` replaces the root `ordnung.toml` for `tests/test_orders.py`.
To keep the root settings and change just one option for tests, use a
[file override](../advanced/files.md) in the root file.

Inspect the selected file and effective settings, then list the files a project check will read.

```sh { .copy }
ordnung check --show-settings orders.py
ordnung check --show-files
```

Pass [`--config PATH`](../reference/cli.md#options) to use one file for all paths.
An explicit `--config pyproject.toml` requires a `tool.ordnung` table.
An unrelated `pyproject.toml` is skipped during automatic discovery.

## File selection

Directory scans apply the exclusions from the active configuration at each level.
A parent can exclude a whole subproject before ordnung reads its configuration.
Explicit paths bypass exclusions unless you pass `--force-exclude`. Overlapping inputs
such as `src` and `src/app.py` still process each file once.

See [`exclude`](../reference/configuration.md#exclude), [`extend-exclude`](../reference/configuration.md#extend-exclude)
and [`respect-gitignore`](../reference/configuration.md#respect-gitignore).

## Python version

An explicit [`target-version`](../reference/configuration.md#target-version) wins.
Otherwise ordnung uses `project.requires-python` from the same directory as the selected
configuration. This works even when the settings live in `.ordnung.toml` or `ordnung.toml`.
Without any ordnung configuration, the nearest `pyproject.toml` with `requires-python`
supplies the version. The fallback is `py312`.

The target affects how ordnung handles annotations. Your interpreter must still
understand the syntax in your files.
