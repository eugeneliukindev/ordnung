# In the editor

`ordnung server` is a language server: the editor starts it and talks to it over the
[Language Server Protocol](https://microsoft.github.io/language-server-protocol/). It needs the extra `lsp`:

```sh
pip install "ordnung[lsp]"
```

| In the editor | What ordnung does |
| --- | --- |
| as you type, open or save a file | marks each member out of order, and each comment that does nothing, with its code |
| the quick fix of a mark, or "fix all" | puts the members of the file in order |
| "format document" | puts the members of the file in order |

The server reads the config of each file as `ordnung check` does, and leaves alone a file the config excludes. It
writes no file and runs no formatter: the editor formats the code as it always does.

## PyCharm and the other IDEs of JetBrains

1. Install the plugin **LSP4IJ**: *Settings | Plugins | Marketplace*.
2. In the tool window **Language Servers**, add a **New Language Server**:
    - *Server*: the name `ordnung`, the command `ordnung server`, or the full path of `ordnung` in the environment of
      the project, as `.venv/bin/ordnung server`.
    - *Mappings*: the language `Python`, with the language id `python`.
3. Open a Python file: a member out of order is marked, and `Alt+Enter` on it offers **Order the members**.

PyCharm keeps its own formatter of Python for **Reformat Code**: the members are put in order with **Order the
members**. The tool window **Language Servers** shows the state of the server, and the messages it exchanges once
tracing is on.

## Neovim

From Neovim 0.11, in `init.lua`:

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

In `languages.toml`, beside the language servers Python has already:

```toml
[language-server.ordnung]
command = "ordnung"
args = ["server"]

[[language]]
name = "python"
language-servers = ["ruff", "ordnung"]
```

## Zed

Zed starts a language server from an extension of its own, so ordnung runs there as a formatter: it reads the
buffer on stdin and writes it back in order. Put it before ruff, and one **Format** does both, on save as well:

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

VS Code, and Cursor built on it, start a language server from an extension, and ordnung has none yet. ordnung orders
a file on save with the extension **Run on Save**, in `settings.json`:

```json
{
  "emeraldwalk.runonsave": {
    "commands": [
      {
        "match": "\\.pyi?$",
        "cmd": "ordnung format --quiet ${file}"
      }
    ]
  }
}
```

The command runs once the file is saved, and the editor reloads it. With `formatter = "ruff"` in
[the config](settings.md#formatter), the file ordnung changed comes out formatted too.

## Order on save, with no server

An editor that runs a command on save runs `ordnung format` on the file, and puts it through the formatter of
[`formatter`](settings.md#formatter) as well:

```sh
ordnung format path/to/file.py
```

## See also

- [Commands](../reference/commands.md): the codes the marks carry.
- [Some files](some-files.md#comments-in-the-code): the comments that keep a member in place.
