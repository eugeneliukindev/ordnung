# pre-commit and prek

Both runners read `.pre-commit-config.yaml`. Choose a published tag that supports your
[configuration keys](../advanced/migration.md#rename-configuration-keys).

## Tagged checkout

Use this hook once the tag is available. For an unreleased checkout, use the [local hook](#local-checkout).

```yaml { .copy }
repos:
  - repo: https://github.com/eugeneliukindev/ordnung
    rev: v0.6.0
    hooks:
      - id: ordnung-check
```

## Local checkout

Install ordnung from the checkout first.

```yaml { .copy }
repos:
  - repo: local
    hooks:
      - id: ordnung-format
        name: ordnung format
        entry: ordnung format --force-exclude
        language: system
        types_or: [python, pyi]
        require_serial: true
```

- `ordnung-check` reports violations. Add `args: [--fix]` to fix ordering violations.
- `ordnung-format` rewrites the files. Run it before your project formatter.
- Both published hooks pass `--force-exclude` so ignored files stay excluded.

=== "pre-commit"

    ```sh { .copy }
    pre-commit run --all-files
    ```

=== "prek"

    ```sh { .copy }
    prek run --all-files
    ```
