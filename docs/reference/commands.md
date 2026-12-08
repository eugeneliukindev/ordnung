# Commands

The commands are in [Use](../getting-started.md). Their options:

| Option | Of | What it does |
| --- | --- | --- |
| `--fix` | check | reorders the files |
| `--diff` | check | prints what `--fix` would change, and changes nothing, even beside `--fix` |
| `--exit-non-zero-on-fix` | check | exits with 1 when `--fix` changed a file |
| `--output-format full\|concise\|github\|json` | check | how to print the violations; `full` by default |
| `--statistics` | check | the count of the violations of each code |
| `--check` | format | changes nothing; exits with 1 when a file would change |
| `--diff` | format | prints the diff, changes nothing, even beside `--check`; exits with 1 when a file would change |
| `PATHS` | both | the files and directories to read; `.` when none is given |
| `PATHS` | groups | the files and directories to show; one at least |
| `--config PATH` | both | takes this file of the config for every file, in place of the nearest one |
| `--formatter none\|ruff\|black` | both | puts each file ordnung changed through this formatter, in place of `formatter` of the config |
| `--exclude GLOB` | both | a pattern of what to leave out, in place of `exclude` of the config; may be given again |
| `--extend-exclude GLOB` | both | a pattern of what to leave out, besides those of the config; may be given again |
| `--force-exclude` | both | leaves out the excluded files even when they are named outright, as pre-commit names them |
| `--stdin-filename PATH` | both | reads the code from stdin, as the file of this path, and writes it to stdout |
| `--show-settings FILE` | both | prints the settings that apply to the file, and where they come from, and stops |
| `--show-files` | both | lists the files the command would read, and stops |
| `-q`, `--quiet` | both | prints the violations and the diffs alone |
| `-v`, `--verbose` | both | prints each file as it is read |
| `--no-cache` | both | reads every file, also those found in order before |

ordnung remembers the files it found in order in `.ordnung_cache`, in the directory of the config, and does not read
them again until they or their settings change. The directory holds a `.gitignore` of its own, so git leaves it out,
and a `CACHEDIR.TAG`, so backups do; each run keeps the files of its own version alone.

| Exit code | When |
| --- | --- |
| 0 | every file is in order, or was reordered |
| 1 | a violation is left, a file would change under `--check` or `--diff`, or `--fix` changed one under `--exit-non-zero-on-fix` |
| 2 | a mistake in the config, a file that is no Python, a wrong argument, or a bug of ordnung |

| Code | Violation |
| --- | --- |
| `ORD001` | a member of a module out of order |
| `ORD002` | a member of a class out of order |
| `ORD003` | a comment `# ordnung: <word>` of a word ordnung does not know, which does nothing |
| `ORD004` | a `# noqa` naming a code of ordnung that keeps nothing in place |

`ordnung check --fix` puts `ORD001` and `ORD002` right; `ORD003` and `ORD004` are left to you, and keep the exit code
1 until they are fixed.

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

??? example "`ordnung groups`"

    ```text
    $ ordnung groups app/models.py
    app/models.py
      module
         1  docstring  """The models."""
         4  function   make_settings
         8  constant   SETTINGS         kept after function `make_settings` at line 4: it is needed at import
         9  barrier    print("loaded")
        10  constant   LIMIT            kept after the barrier at line 9
      class User (order django-model)
        14  field      name
        15  field      email
        19  name:save  save
    ```

!!! note

    Before it writes, every run checks that it changed nothing but the order of the members. A bug of ordnung stops the
    run with no file written.
