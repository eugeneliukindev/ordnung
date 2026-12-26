# ordnung

ordnung checks and fixes the order of declarations in Python modules and classes.
Use it to keep constructors above other methods, group factory methods together or
put test setup before tests.

## Preview a change

Run this on an existing Python file. Replace `orders.py` with its path.

```sh { .copy }
uvx ordnung format --diff orders.py
```

For example, the default order moves the method below the fields it uses.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-overview/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="5 6"
    --8<-- "docs-overview/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-overview/change.diff"
    ```

A preview leaves the file untouched. Use `ordnung check` to report violations and
`ordnung format` to apply the changes. ordnung reads source without importing your project.

## Where to start

- [Install ordnung](installation.md) and [follow the tutorial](tutorial/first-steps.md) to check a small shop project.
- [Understand the order](tutorial/how-it-works.md) or [investigate an unexpected result](help/faq.md).
- [Choose a preset](reference/presets.md), [use built-in groups](tutorial/built-in-groups.md) or [define a custom group](tutorial/custom-groups.md).
- [Find a framework](examples/index.md) or [use ordnung alongside Ruff or Black](integrations/formatters.md).
- [Look up a setting](reference/configuration.md) or [check a diagnostic code](reference/diagnostics.md).
