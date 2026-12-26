# pre-commit and prek

Both runners can read `.pre-commit-config.yaml`. Use a published tag matching your configuration.
For a development checkout, use the local example below until the release tag exists.

## Published release

```yaml
repos:
  - repo: https://github.com/eugeneliukindev/ordnung
    rev: v0.6.0
    hooks:
      - id: ordnung-check
```

## Local checkout

Install ordnung from the checkout first.

```yaml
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

    ```sh
    pre-commit run --all-files
    ```

=== "prek"

    ```sh
    prek run --all-files
    ```
