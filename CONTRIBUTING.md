# Contributing

Thanks for your help. You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```sh
just install   # every dependency group
just fmt       # order the members, format the code and fix what ruff can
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

A name comes in by `from`, as `from dataclasses import dataclass` or `from ordnung._internal.cli.report import shown`;
a module is imported whole only where Python code imports it so, as `ast`, `re`, `json`, `tokenize`, `msgspec` or
`click`, and read as `ast.parse`. The modules of ordnung always come in by `from`.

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
| known in order | the cache saw the file in order, as it is now, with the same settings: it is not read again |
| stretch | statements as written: the lines above them and their own; the simple statements of a line together |
| code part | the stretches of a part, which `join` writes back in their arrangement |
| receivers | the names a method reads the members of its class by: `self`, `cls`, the name of the class |
| needs | a part needs another at import: it reads a name the other defines as the module runs |
| reads | a part reads a name another defines, at import or later |
| fits | `fits(member)`: whether a member is of a group, meets a condition, or goes to a place |

A function name tells its contract: what it costs, whether it raises, whether it touches the disk.

| Name | Contract | Example |
| --- | --- | --- |
| `x_of`, a property | cheap and pure, raises nothing | `statement_of`, `rule_of`, `Member.visibility` |
| `build_x` | a new object from the tables; raises `ConfigMistake` | `SettingsBuilder.build`, `_build_order` |
| `parse_x` | foreign text into a type of ours | `parse_target_version`, `parse_pragma` |
| `read_x` | from the disk or from bytes | `read_config_file`, `SourceFile.read` |
| `load_x` | from the disk, once, then kept | `_load_gitignore`, `_load_digests` |
| `find_x` | searches the outside: files, the `PATH` | `find_formatter`, `Files.find` |
| `resolve` | a name to what it names, as Python resolves it | `Scopes.resolve`, `_resolve_place` |
| `check_x` | raises `ConfigMistake` for the first mistake | `_check_groups` |
| `x_mistake` | the first mistake, or `None` | `SettingsBuilder.mistake`, `_unused_group_mistake` |
| `render_x` | text for the user | `render_violations` |
| a participle | the same thing, changed | `_with_presets`, `_laid_over` |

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

## When a linter disagrees

Fix the code when the linter points at a real smell: a name that tells nothing, a function that does two things, a
branch nobody reaches. Silence it only when the code is right as it is, and say why after a ` - `:

- **In the line**, for an exception of one place, such as an API of another library: `# noqa: ANN401 - click passes
  each option by its name`.
- **In `per-file-ignores` of `pyproject.toml`**, for what a whole module is made of, such as a function for each kind
  of statement: `"src/ordnung/_internal/source/members.py: WPS202",  # a function for each kind of statement`.
- **In the `ignore` list**, for a decision of the whole project, with its reason beside it.

A rule of wemake that only counts, such as of members or of imports, is no reason to split a module that holds one
piece of knowledge: one deep module with a reasoned ignore reads better than two shallow ones.
