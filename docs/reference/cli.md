# CLI reference

| Command | Effect |
| --- | --- |
| `ordnung check [PATHS]` | Report members out of order |
| `ordnung format [PATHS]` | Rewrite files |
| `ordnung groups PATHS` | Explain groups and constraints for one or more paths |
| `ordnung rule ORD002` | Explain a diagnostic code |
| `ordnung server` | Start the [language server](../integrations/editors.md) |
| `ordnung version` | Print the installed version |

## Read the groups report

Save the following as `models.py` in an empty directory.

```python
from dataclasses import dataclass
from typing import ClassVar


class User:
    name: str
    age: int = 18
    count = 0


@dataclass
class Profile:
    name: str
    age: int = 18
    count: ClassVar[int] = 0
```

Run `ordnung groups models.py` with the default preset.

```text
models.py
  module
     1  import          dataclasses
     2  import          typing
     5  class           User
    12  class           Profile
  class User
     6  attribute       name
     7  attribute       age
     8  attribute       count
  class Profile (order dataclass)
    13  attribute       name
    14  attribute       age
    15  class-variable  count        kept after attribute `age` at line 14: annotations, fields and enum members keep their relative order
```

Read the report in source order. The number on the left is the line in the file.

- `User` uses the general class order. All three declarations match `attribute`.
- `Profile` uses the dataclass order. Its constructor accepts `name` and `age`.
  Both fields use the default `attribute` position. `ClassVar` excludes `count` from that constructor.
- The [default order](configuration.md#the-default-config) puts class variables before fields.
  The explanation on line 15 tells you why `count` stays after `age`.
  [Declaration order](../advanced/safety.md#declaration-order) takes priority here.

Use `ordnung check --show-settings models.py` to inspect the effective configuration for the file.

## Options

"Both" means `check` and `format`. The `groups` command also accepts `--config FILE`.
Use `-h` or `--help` on any command.

| Option | Command | Effect |
| --- | --- | --- |
| `--fix` | check | Apply ordering fixes |
| `--diff` | both | Preview changes without writing files, even alongside `--fix` or `--check` |
| `--exit-non-zero-on-fix` | check | Return 1 when a fix changed a file |
| `--output-format` | check | Select `full` (default), `concise`, `github` or `json` |
| `--statistics` | check | Count violations by diagnostic code |
| `--check` | format | Leave files unchanged and return 1 if a file would change |
| `PATHS` | both | Files and directories, default `.` |
| `PATHS` | groups | One or more paths |
| `--config PATH` | both | Use one configuration for all files |
| `--formatter` | both | Override the configured formatter with `none`, `ruff` or `black` |
| `--exclude GLOB` | both | Replace configured exclusions. Repeat for more patterns |
| `--extend-exclude GLOB` | both | Add an exclusion pattern. Repeat for more patterns |
| `--force-exclude` | both | Apply exclusions even to explicit file arguments |
| `--stdin-filename PATH` | both | Read stdin with settings for this path. Use `format` for reordered stdout |
| `--show-settings FILE` | both | Print effective settings and their source |
| `--show-files` | both | List files selected by discovery |
| `-q`, `--quiet` | both | Suppress summaries |
| `-v`, `--verbose` | both | Print each file as it is read |
| `--no-cache` | both | Analyze every file without reading or updating the cache |

The `.ordnung_cache` directory stores digests of unchanged files with no diagnostics.
Ordnung still reads each file to check its content and settings. A matching digest skips
analysis. Warnings about comments appear on every check until you resolve them.

## Exit codes

| Exit code | When |
| --- | --- |
| 0 | All files are in order or were fixed |
| 1 | Violations remain, a preview found changes, or fixes were applied with `--exit-non-zero-on-fix` |
| 2 | Invalid configuration, source or arguments, or an internal error |

## Diagnostics

| Code | Violation |
| --- | --- |
| `ORD001` | Module member out of order |
| `ORD002` | Class member out of order |
| `ORD003` | Unknown directive such as `# ordnung: of` |
| `ORD004` | Unused ordnung suppression in a `# noqa` comment |

`ordnung check --fix` fixes `ORD001` and `ORD002`. Correct `ORD003` and `ORD004` manually.

??? example "The output formats"

    ```text
    $ ordnung check
    app.py:5:1: ORD001 constant `LIMIT` must come first
         5 | LIMIT = 1

    Found 1 error.
    [*] 1 fixable with `ordnung check --fix`.

    $ ordnung check --output-format concise
    app.py:5:1: ORD001 constant `LIMIT` must come first
    Found 1 error.
    [*] 1 fixable with `ordnung check --fix`.

    $ ordnung check --output-format github
    ::error title=ordnung (ORD001),file=app.py,line=5,col=1::constant `LIMIT` must come first

    $ ordnung check --output-format json
    [
      {
        "code": "ORD001",
        "message": "constant `LIMIT` must come first",
        "filename": "app.py",
        "line": 5,
        "column": 1
      }
    ]
    ```

!!! note

    Ordnung analyzes files in batches. The CLI waits for analysis to finish before writing
    changes. An internal failure during analysis leaves earlier batches untouched.
    This does not roll back writes if the filesystem fails during the write phase.
