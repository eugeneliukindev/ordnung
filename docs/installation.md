# Installation

| Command | For |
| --- | --- |
| `pip install ordnung` | a project or an environment |
| `uv tool install ordnung` | a tool of its own |
| `uv add --dev ordnung` | the dev dependencies of a project |
| `pip install "ordnung[ruff]"` | with ruff, to format each file ordnung changes; or `ordnung[black]` |
| `pip install "ordnung[lsp]"` | with the language server, for [the editor](guide/tools.md#in-the-editor) |

Python 3.12 to 3.15, with or without the GIL.

ordnung reads code with the parser of the Python it runs on: run it on the newest Python your code is written
for, or code with newer syntax fails to parse.
