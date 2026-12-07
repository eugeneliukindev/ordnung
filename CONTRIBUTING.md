# Contributing

Thanks for your help. You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```sh
just install   # every dependency group
just fmt       # format the code and fix what ruff can
just check     # the linters, the type checkers and the dependencies
just test      # every test, with coverage
just nox       # the tests on each Python ordnung supports
```

`uv run prek install` runs the checks before each commit.

A release goes out when a release is published on GitHub with a tag such as `v1.2.3`: the version in `pyproject.toml`
must match the tag, and every check must pass first.

## How the code is laid out

```mermaid
flowchart TB
    cli --> app --> config
    config --> core & outside
    core & outside --> source --> domain
```

| Package | What it knows |
| --- | --- |
| `domain` | the rules of ordering, in plain Python: members, groups, orders, the safety rules, the planner |
| `source` | `ast` and `tokenize`: reads a module into bodies of parts, writes their lines back in their arrangement |
| `core` | one file in, the same file in order out: read, plan, write |
| `config` | the tables of the config, the presets, and the settings they make for the core |
| `outside` | the file system: which files to read, the formatters, the cache |
| `app` | a run over many files, in parallel |
| `cli` | the commands and their reports |

Each package imports only those below it, never one above; import-linter checks it.

## The words of the code

One word for one thing, the same in every package:

| Word | Means |
| --- | --- |
| body | the body of the module or of a class: what is ordered |
| body kind | whether a body is that of the module or of a class |
| part | what moves whole: a member, a barrier, or the comments that head a section |
| member | a part with a name: a class, a function, an assignment, an import |
| barrier | a part that stays where it is; nothing passes it |
| group | what a member is: built-in, as `property`, or of the user, from `groups` |
| place | an entry of an order: a group, `*`, `private` or `mangled` |
| order | the places of a module or of a class, top down, as the config sets them |
| arrangement | the parts of a body in the order decided, by their indices |
| plan | what is decided for a body: its arrangement, the members that move, where each goes |
| in order | no member has to move |
| needs | a part needs another at import: it reads a name the other defines as the module runs |
| reads | a part reads a name another defines, at import or later |
| fits | `fits(member)`: whether a member is of a group, meets a condition, or goes to a place |

## How to add

**A built-in group.** Add a `BuiltinGroup` to `domain/groups.py`, under its parent, and put it in `MODULE_GROUPS` or
`CLASS_GROUPS`; add it to the private variants if a member of it may have a private name. Add a case to
`tests/test_groups.py` and a line to `docs/reference/groups.md`.

**A safety rule.** Add a rule to `domain/rules.py`: a callable that takes a body and yields the constraints it keeps,
with a `Reason` that says why. List it in `Planner.plan` of `domain/planner.py`. Add a case to `tests/cases` that would
break without it, and a row to `docs/reference/safety.md`.

**A preset.** Add a member to `Preset` in `config/schema.py` and its tables to `preset_of` in `config/presets.py`.
Write it out in `docs/presets.md`: a test checks the page against the code.

**A key of the config.** Add a field to the table it belongs to in `config/schema.py`, with its default; read it where
it is used, through `SettingsBuilder` in `config/builder.py`. Add it to `docs/reference/keys.md`, to the full config
there, and to the guide page it belongs to.

**A case.** A directory in `tests/cases` with `input.py`, `expected.py` and, when the defaults are not meant, an
`ordnung.toml`: `tests/test_reorder.py` runs each.
