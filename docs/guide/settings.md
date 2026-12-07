# Other settings

## Config

```toml
[tool.ordnung]
target-version = "py312"     # not set: from requires-python
sort = "source"              # "source" | "name" | "calls"
section-comments = "barrier" # "barrier" | "attach"
formatter = "none"           # "none" | "ruff" | "black"
safe-decorators = ["property", "functools.cache"]  # replaces the default list
extend-safe-decorators = ["app.cache.memoize"]     # adds to it
```

Each key below shows its default; [Keys](../reference/keys.md) lists them all.

## `sort`

```toml
[tool.ordnung]
sort = "name"
```

| Value | Inside a group |
| --- | --- |
| `"source"` | as written; the default |
| `"name"` | by name |
| `"calls"` | each member right above what it calls, as a newspaper reads: the story, then the details |

- A [group of your own](groups.md) and a [nested order](nested-orders.md) can set their own `sort`.
- Fields always keep their order.

??? example "`sort = \"calls\"`"

    ```toml
    [tool.ordnung]
    sort = "calls"
    ```

    === "Before"

        ```python
        def _open(path):
            return path.open()


        def _read(path):
            return _open(path).read()


        def load(path):
            return _read(path).split()
        ```

    === "After"

        ```python
        def load(path):
            return _read(path).split()


        def _read(path):
            return _open(path).read()


        def _open(path):
            return path.open()
        ```

    - It counts calls inside one group: with `private-function` listed, `_read` stays among the private functions.
    - In a class a method calls another by `self`, `cls` or the name of the class.
    - Members that call each other in a ring keep the order of the source among them.
    - What a member depends on as the module is imported still goes above it: see
      [What ordnung never moves](../reference/safety.md).

## `section-comments`

```toml
[tool.ordnung]
section-comments = "attach"
```

What a comment with a blank line below it does:

```python
LIMIT = 1

# --- helpers ---


def _parse(): ...
```

| Value | The comment |
| --- | --- |
| `"barrier"` | heads a section: it stays, and no member passes it; the default |
| `"attach"` | moves with the member below it |

A comment right above a member always moves with it.

## `formatter`

```toml
[tool.ordnung]
formatter = "ruff"   # or "black"; "none" by default
```

ordnung spaces a moved member as its new neighbours are spaced; a formatter brings each file it changed to the
style of the project, as it formats the rest.

- Only a file ordnung changed goes through the formatter: a file in order is left as it is, formatted or not, so
  ordnung is no formatter of the whole project and a second run changes nothing.
- ruff is the one installed beside ordnung, by `ordnung[ruff]`, or else the one on the PATH; black runs as
  `python -m black` when it is installed beside ordnung, or else from the PATH.
- A formatter that is installed nowhere stops the run before any file is read, with exit code 2. A formatter that
  fails on a file leaves the file as it was and is an error of that file: the others go on, and the run ends with 2.
- `--formatter` on [the command line](../reference/commands.md) sets it for one run; an override does not set it.

## `safe-decorators`

```toml
[tool.ordnung]
extend-safe-decorators = ["app.cache.memoize", "app.signals.*"]
```

Definitions under a decorator keep their order among themselves, as the decorator may register them, as a route of a
web framework does. A decorator in `safe-decorators` registers nothing, so its definitions move freely.

| Key | Value | Default |
| --- | --- | --- |
| `safe-decorators` | globs of full names; replaces the list | [the default list](../reference/keys.md#the-default-config) |
| `extend-safe-decorators` | adds to it | `[]` |

A full name goes through the imports: `@cache` after `from functools import cache` is `functools.cache`.

## `target-version`

```toml
[tool.ordnung]
target-version = "py314"
```

The oldest Python the code runs on, `py312` to `py315`. From `py314` annotations are lazy, so they depend on nothing above
them; `from __future__ import annotations` does the same.

!!! note

    Not set, it comes from `requires-python`: the highest bound from below wins; below 3.12, or with none, `py312`.

## See also

- [What ordnung never moves](../reference/safety.md): what `safe-decorators` and `target-version` keep in place.
- [Keys](../reference/keys.md): every key and its default.
