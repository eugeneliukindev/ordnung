# Custom groups

Two class methods build an order. Put the factory that reads CSV above `empty` and
keep the constructor first. A [custom group](../reference/configuration.md#class-groups) can select by method kind and name together.

## Define the group

Start with an empty directory. If you already have `[class]` in `ordnung.toml`, edit
its `order` and add `groups.factories` in that section. TOML allows a table header only once.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-factories/ordnung.toml"
```

A method must be a `classmethod` **and** match `from_*`. The `...` entry keeps the remaining
preset groups. A regular method named `from_cache` would fail the first condition.

## See the effect

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="orders.py" }
    --8<-- "docs-factories/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="orders.py" hl_lines="6 7 8"
    --8<-- "docs-factories/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff orders.py"
    --8<-- "docs-factories/change.diff"
    ```

Save **Before** next to `ordnung.toml`, then inspect the selected group and preview the move.

```sh { .copy }
ordnung groups orders.py
ordnung format --diff --quiet orders.py
```

`from_csv` now belongs to `factories`. The other class method, `empty`, keeps its original
group. Putting the factory above it is the only change.

The [service rule in the tutorial](first-steps.md#set-a-convention-for-services)
shows how to restrict a change to matching classes.

## Combine filters

Each filter narrows the match. For example, `name = ["from_*", "parse_*"]` accepts either
prefix. Add `kind = ["classmethod"]` to require a class method as well. If more than one custom
group matches, the first one listed in `order` wins.

See [Group filters](../reference/filters.md) for all keys, value types and where each key is valid.

## Route handlers

Make the HTTP entry points easy to find. Choose the scope where your handlers live.
Both examples use custom groups and need no plugin.

### FastAPI - module functions

Match the decorators written on the local router. Keep the router assignment above
the functions that use it.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-fastapi/ordnung.toml"
```

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="routes.py" }
    --8<-- "docs-fastapi/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="routes.py" hl_lines="7 8 9"
    --8<-- "docs-fastapi/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff routes.py"
    --8<-- "docs-fastapi/change.diff"
    ```

The helper `total` is looked up when the handler runs. The decorator needs `router`
as soon as the module is imported. If your variable is `api`, use `api.get` and `api.post`.

### Litestar - controller methods

Use a named order to restrict the change to controllers. Imported decorators match by
qualified name, so `get` imported from `litestar` matches `litestar.get`.

```toml { .copy title="ordnung.toml" }
--8<-- "docs-litestar/ordnung.toml"
```

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="controllers.py" }
    --8<-- "docs-litestar/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="controllers.py" hl_lines="7 8 9"
    --8<-- "docs-litestar/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff controllers.py"
    --8<-- "docs-litestar/change.diff"
    ```

`path` stays above the handler. `total` moves below it. To add a PUT handler, include
`litestar.put` in the same filter.

!!! warning "Check route registration"

    The order of two routes can affect which request matches first. Preserve their order
    within the group and [review registration side effects](../advanced/safety.md#comments-and-registration).
