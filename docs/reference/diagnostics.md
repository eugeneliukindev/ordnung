# Diagnostics

Read a code in the terminal with `ordnung rule` or choose it below.

```sh { .copy }
ordnung rule ORD002
```

| Code | What triggered it | Automatic fix |
| --- | --- | --- |
| [ORD001](#ord001) | Module member out of order | Yes |
| [ORD002](#ord002) | Class member out of order | Yes |
| [ORD003](#ord003) | Unknown directive | No |
| [ORD004](#ord004) | Unused suppression | No |

## `ORD001`

A declaration sits outside its configured position in the module. For example, the
default order puts a constant above a function.

=== "Before"

    <!-- fmt:off -->
    ```python { .copy title="limits.py" }
    --8<-- "docs-module/input.py"
    ```
    <!-- fmt:on -->

=== "After"

    <!-- fmt:off -->
    ```python title="limits.py" hl_lines="1"
    --8<-- "docs-module/expected.py"
    ```
    <!-- fmt:on -->

=== "Diff"

    ```diff title="ordnung format --diff limits.py"
    --8<-- "docs-module/change.diff"
    ```

Use `ordnung check --fix` to apply the move. When a declaration must stay in place
to keep an [import-time dependency](../advanced/safety.md#preserve-an-import-time-dependency)
intact, ordnung respects that constraint.

## `ORD002`

A member is out of place inside a class. A field below a regular method is a common
example. [The tutorial](../tutorial/first-steps.md#check-one-file) shows the diagnostic
and its exact patch.

Check `ordnung groups orders.py` first if a class has a [framework order](../examples/index.md).
Preview with `ordnung format --diff orders.py`, then apply with `ordnung format orders.py`.

## `ORD003`

A comment starts with `# ordnung:` but its directive is unknown. A typo such as
`# ordnung: of` has no effect. Choose the [directive](../advanced/safety.md#skip-code)
that matches your intent. Only the author knows which region to protect.

To start a protected region, correct the comment to `# ordnung: off`.

## `ORD004`

A specific `noqa` code no longer keeps a declaration in place. Removing that code
would leave the final order unchanged. Remove only the unused code and preserve any
suppression another tool still needs.

For example, shorten `# noqa: ORD002, D102` to `# noqa: D102` when only ORD002 is unused.

A bare `# noqa` can affect several tools. ordnung leaves it alone.
