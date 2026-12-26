# Ruff and Black

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    formatter = "ruff"   # or "black" - "none" by default
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    formatter = "ruff"   # or "black" - "none" by default
    ```

The [`formatter` setting](../reference/configuration.md#formatter) applies only to rewrites.
`ordnung check` reports problems without changing the source. `ordnung check --fix` and `ordnung format`
keep the spacing between members that move together. When moving a constant past a function, ordnung leaves
the function's blank lines with the function. Assignments newly adjacent in the same group share a block.
An optional formatter then formats each changed file.

With `formatter = "none"`, `LIMIT=100` moves above `load` and its spacing stays intact.
With `formatter = "ruff"`, Ruff also adjusts the spaces in the assignment and call.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="store.py" }
    def load(path):
        return Store( path )


    LIMIT=100
    ```
    <!-- fmt:on -->

=== "After"

    ```python title="store.py"
    LIMIT = 100


    def load(path):
        return Store(path)
    ```

=== "Diff"

    ```diff title="ordnung format --formatter ruff --diff store.py"
    --- store.py
    +++ store.py
    @@ -1,5 +1,5 @@
    -def load(path):
    -    return Store( path )
    +LIMIT = 100


    -LIMIT=100
    +def load(path):
    +    return Store(path)
    ```

Install `ordnung[ruff]` or `ordnung[black]` to make the formatter available alongside
ordnung. Otherwise put its executable on `PATH`. Use `--formatter` to override the
configuration for one run.

Only changed files go through the formatter. A missing executable stops the run before
reading any files. A formatter failure leaves that file unchanged and the run exits with code 2.

## Alembic

Run ordnung on generated migrations before the project formatter.

```ini { .copy }
# alembic.ini
[post_write_hooks]
hooks = ordnung, ruff

ordnung.type = module
ordnung.module = ordnung
ordnung.options = format REVISION_SCRIPT_FILENAME

ruff.type = module
ruff.module = ruff
ruff.options = format REVISION_SCRIPT_FILENAME
```

Ordnung uses the [configuration closest to the migration](../tutorial/configuration.md).
