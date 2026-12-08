# With other tools

## A formatter

```toml
[tool.ordnung]
formatter = "ruff"   # or "black"; "none" by default
```

ordnung spaces a moved member as its new neighbours are spaced; a formatter brings each file it changed to the
style of the project, as it formats the rest.

=== "Before"

    <!-- fmt:off -->
    ```python
    def load(path):
        return Store( path )


    LIMIT=100
    ```
    <!-- fmt:on -->

=== "none"

    <!-- fmt:off -->
    ```python
    LIMIT=100


    def load(path):
        return Store( path )
    ```
    <!-- fmt:on -->

    The constant goes up; the code is left as written.

=== "ruff"

    ```python
    LIMIT = 100


    def load(path):
        return Store(path)
    ```

    The file ordnung changed goes through `ruff format`.

- Only a file ordnung changed goes through the formatter: a file in order is left as it is, formatted or not, so
  ordnung is no formatter of the whole project and a second run changes nothing.
- ruff is the one installed beside ordnung, by `ordnung[ruff]`, or else the one on the PATH; black runs as
  `python -m black` when it is installed beside ordnung, or else from the PATH.
- A formatter that is installed nowhere stops the run before any file is read, with exit code 2. A formatter that
  fails on a file leaves the file as it was and is an error of that file: the others go on, and the run ends with 2.
- `--formatter` on [the command line](../reference/commands.md) sets it for one run; an override does not set it.

## pre-commit and prek

The hook of ordnung, and how to run it: see [First run](../getting-started.md#with-pre-commit-or-prek).

## Alembic

Alembic runs a hook over each migration it writes: ordnung goes first, then the formatter of the project.

```ini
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

The migration is read by the config of its path, as any file `ordnung format` is given.

## In the editor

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

### PyCharm and the other IDEs of JetBrains

1. Install the plugin **LSP4IJ**: *Settings | Plugins | Marketplace*.
2. In the tool window **Language Servers**, add a **New Language Server**:
    - *Server*: the name `ordnung`, the command `ordnung server`, or the full path of `ordnung` in the environment of
      the project, as `.venv/bin/ordnung server`.
    - *Mappings*: the language `Python`, with the language id `python`.
3. Open a Python file: a member out of order is marked, and `Alt+Enter` on it offers **Order the members**.

PyCharm keeps its own formatter of Python for **Reformat Code**: the members are put in order with **Order the
members**. The tool window **Language Servers** shows the state of the server, and the messages it exchanges once
tracing is on.

### Neovim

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

### Helix

In `languages.toml`, beside the language servers Python has already:

```toml
[language-server.ordnung]
command = "ordnung"
args = ["server"]

[[language]]
name = "python"
language-servers = ["ruff", "ordnung"]
```

### Zed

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

### VS Code and Cursor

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
[the config](#a-formatter), the file ordnung changed comes out formatted too.

### Order on save, with no server

An editor that runs a command on save runs `ordnung format` on the file, and puts it through the formatter of
[`formatter`](#a-formatter) as well:

```sh
ordnung format path/to/file.py
```

## See also

- [Commands](../reference/commands.md): the codes the marks carry.
- [Keep in place](keep-in-place.md): the comments that keep a member in place.
