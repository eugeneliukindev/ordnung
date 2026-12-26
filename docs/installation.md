# Installation

Choose how you want to use ordnung. For a first look, run it once on a file you know.
For a team, add it to your project so contributors and CI use the same release.

You need Python 3.12 through 3.15. Use a Python version that understands the syntax in your files.

If you are upgrading from 0.5, [update the configuration](advanced/migration.md)
before applying any changes.

## Install the command

=== ":simple-uv:{ .brand-uv } uv"

    ```sh { .copy }
    uv tool install ordnung
    ```

=== ":simple-pypi:{ .brand-pypi } pip"

    In an activated virtual environment, run

    ```sh { .copy }
    python -m pip install ordnung
    ```

=== ":simple-python: pipx"

    ```sh { .copy }
    pipx install ordnung
    ```

Compare the installed version with the one in the header.

```sh { .copy }
ordnung version
```

## Add a development dependency

=== ":simple-uv: uv"

    ```sh { .copy }
    uv add --dev ordnung
    uv run ordnung check .
    ```

=== ":simple-poetry:{ .brand-poetry } Poetry"

    ```sh { .copy }
    poetry add --group dev ordnung
    poetry run ordnung check .
    ```

Commit your lockfile. Prefix the following examples with `uv run` or `poetry run` when
using a project environment.

## Optional tools

Install the extra that matches your workflow. For example, to use Ruff and the editor server together, run

```sh { .copy }
uv add --dev "ordnung[ruff,lsp]"
```

| Extra | When to install it |
| --- | --- |
| `ruff` | [Format changed code with Ruff](integrations/formatters.md) |
| `black` | [Use Black as the formatter](integrations/formatters.md) |
| `lsp` | [Connect an editor to the language server](integrations/editors.md) |
