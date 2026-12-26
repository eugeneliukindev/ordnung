# Configure a project

Start with the defaults and list only the changes. This example puts properties after
ordinary methods in a regular class.

=== "pyproject.toml"

    ```toml
    [tool.ordnung.class]
    order = ["...", "method", "property"]
    ```

=== "ordnung.toml"

    ```toml
    [class]
    order = ["...", "method", "property"]
    ```

## Find the active configuration

```sh
ordnung check --show-settings orders.py
ordnung check --show-files
```

The first command prints the selected file and effective settings. The second lists the files
that a project-wide check will read.

For each source file, ordnung searches its directory and then its parents. Within a directory
it tries `ordnung.toml`, `.ordnung.toml` and `pyproject.toml` in that order. A `pyproject.toml`
needs a `[tool.ordnung]` table. The nearest configuration replaces its ancestors.
When a walk enters a subproject, its configuration also controls which files to exclude.
A parent can exclude the entire subproject before ordnung enters it.
Use `--config PATH` to apply one configuration to all paths.

## Python version

By default, ordnung infers `target-version` from `project.requires-python` and falls back
to `py312`. The target affects which annotations are evaluated at import time.
It cannot make the running Python parser accept newer syntax.

```toml
[tool.ordnung]
target-version = "py314"
extend-exclude = ["generated/**"]
```

Use `extend-exclude` to keep the default exclusions. `exclude` replaces them.
Explicit file arguments bypass exclusions unless you pass `--force-exclude`.
If the same file appears in multiple inputs, ordnung processes it once.
For example, `ordnung check src src/app.py` reports each issue in `src/app.py` once.

Next, [choose an order](order.md) or inspect the [full configuration](../reference/configuration.md#full-example).
