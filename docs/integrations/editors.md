# Editors

Install the `lsp` extra for editors that connect to `ordnung server` over the
[Language Server Protocol](https://microsoft.github.io/language-server-protocol/).

```sh
pip install "ordnung[lsp]"
```

| In the editor | What ordnung does |
| --- | --- |
| Open, edit or save a file | Report ordering problems and unused or unknown directives |
| Quick fix or "fix all" | Reorder the entire document |
| Format document | Reorder the entire document |

The server uses the same configuration discovery and exclusions as `ordnung check`.
It analyzes the current buffer, skips excluded files and waits for valid Python syntax.
The server sends edits back to the editor. Configure Ruff or Black separately in the editor
if you want additional formatting. The `formatter` setting applies to the CLI.

## PyCharm and other JetBrains IDEs

1. Install **LSP4IJ** from **Settings > Plugins > Marketplace**.
2. In **Language Servers**, add a **New Language Server**.
3. Name it `ordnung` and set the command to `ordnung server` or `.venv/bin/ordnung server`.
4. Map Python to language ID `python`.
5. Open a file and press `Alt+Enter` on a diagnostic to choose **Order the members**.

**Reformat Code** still uses PyCharm's Python formatter.

## Neovim

For Neovim 0.11 or newer, add this configuration to `init.lua`.

```lua
vim.lsp.config("ordnung", {
    cmd = { "ordnung", "server" },
    filetypes = { "python" },
    root_markers = { "pyproject.toml", "ordnung.toml", ".git" },
})
vim.lsp.enable("ordnung")
```

`vim.lsp.buf.code_action()` offers **Order the members**, and `vim.lsp.buf.format()` puts the file in order.

## Helix

Add ordnung alongside your other Python language servers in `languages.toml`.

```toml
[language-server.ordnung]
command = "ordnung"
args = ["server"]

[[language]]
name = "python"
language-servers = ["ruff", "ordnung"]
```

## Zed

Use ordnung as an external formatter. It reads the buffer on stdin and returns the reordered
text on stdout. Place it before Ruff to run both with one **Format** action.

```json
{
  "languages": {
    "Python": {
      "formatter": [
        {
          "external": {
            "command": "ordnung",
            "arguments": ["format", "--quiet", "--stdin-filename", "{buffer_path}"]
          }
        },
        { "language_server": { "name": "ruff" } }
      ]
    }
  }
}
```

`--stdin-filename` tells ordnung the path of the buffer, by which it finds its config and the files it excludes.

## VS Code and Cursor

With the **Run on Save** extension, add a command to `settings.json`.
Use this only for trusted projects because the extension runs a shell command.

```json
{
  "emeraldwalk.runonsave": {
    "commands": [
      {
        "match": "\\.pyi?$",
        "cmd": "ordnung format --quiet \"${file}\""
      }
    ]
  }
}
```

The extension runs the command after saving the file. If you have configured
[a formatter](formatters.md), ordnung also formats the files it changes.
