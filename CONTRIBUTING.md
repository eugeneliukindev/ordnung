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
    cli --> run --> config
    config --> reorder & adapters
    reorder & adapters --> source --> domain
```

| Package or module | What it knows |
| --- | --- |
| `domain` | the rules of ordering, in plain Python: members, groups, orders, the safety rules, the planner |
| `source` | `ast` and `tokenize`: reads a module into bodies of parts, writes their lines back in their permutation |
| `reorder.py` | one file in, the same file in order out: read, plan, write |
| `config` | the tables of the config, the presets, and the settings a file is reordered by |
| `adapters` | the file system: which files to read, the formatters, the cache |
| `run.py` | a run over many files, in parallel |
| `cli` | the commands and their reports |

Each package or module imports only those below it, never one above; import-linter checks it.

A name comes in by `from`, as `from dataclasses import dataclass` or `from ordnung._internal.cli.report import shown`;
a module is imported whole only where Python code imports it so, as `ast`, `re`, `json`, `tokenize`, `msgspec` or
`click`, and read as `ast.parse`. The modules of ordnung always come in by `from`.

## The words of the code

One word for one thing, the same in every package:

| Word | Means |
| --- | --- |
| body | the body of the module or of a class: what is ordered |
| body kind | whether a body is that of the module or of a class |
| part | what the planner orders: a member or a barrier |
| member | a part that may move: a class, a function, an assignment, an import |
| barrier | a part that stays where it is and that nothing passes: code that runs for its effect or a comment keeps, or the comments that head a section |
| group | what a member is: built-in, as `property`, or of the user, from `groups` |
| entry | one line of an order: a group, `*`, `private` or `mangled`; a written entry is one as the `group-order` of the config writes it, before it is resolved |
| order | the entries of a module or of a class, top down, as the config sets them |
| module order, class order | the order of the module; the order of the classes a `match` matches, or of `class.group-order` |
| config file | a file the settings are read from: `ordnung.toml`, `.ordnung.toml` or `pyproject.toml` |
| permutation | the indices of the parts of a body in the order decided |
| plan | what is decided for a body: its permutation, the members that move, where each goes |
| in order | no member has to move |
| known in order | the cache saw the file in order, as it is now, with the same settings: it is not read again |
| span | statements as written: the lines above them and their own; the simple statements of a line together |
| code part | the spans of a part, which `join` writes back in their permutation |
| receivers | the names a method reads the members of its class by: `self`, `cls`, the name of the class |
| depends on | a part depends on another at import: it reads a name the other defines as the module runs; such pairs are the dependencies of a body |
| reads | a part reads a name another defines, at import or later |
| matches | `matches(member)`: whether a member is of a group, meets a condition, goes to an entry, or is of a class order |

A function name tells its contract: what it costs, whether it raises, whether it touches the disk.

| Name | Contract | Example |
| --- | --- | --- |
| `x_of`, a property | cheap and pure, raises nothing | `statement_of`, `preset_of`, `Member.visibility` |
| `build_x` | a new object from the tables; raises `ConfigMistake` | `FileSettings.build`, `_build_order` |
| `parse_x` | foreign text into a type of ours | `parse_target_version`, `parse_pragma` |
| `read_x` | from the disk or from bytes | `read_config_file`, `SourceFile.read` |
| `load_x` | from the disk, once, then kept | `_load_gitignore`, `_load_digests` |
| `find_x` | searches the outside: files, the `PATH` | `find_formatter`, `Files.find` |
| `resolve` | a name to what it names, as Python resolves it | `Scopes.resolve`, `_resolve_place` |
| `check_x` | raises `ConfigMistake` for the first mistake | `_check_groups` |
| `x_mistake` | the first mistake, or `None` | `FileSettings.mistake`, `_unused_group_mistake` |
| `render_x` | text for the user | `render_violations` |
| a participle | the same thing, changed | `_with_presets`, `_laid_over` |
| `matches` | whether a member meets something; pure | `Condition.matches`, `BuiltinGroup.matches` |
| `classify`, `rank` | a member to its groups, a member to its entry | `classify`, `Order.rank` |
| `plan` | a body to what is decided for it; no input or output | `Planner.plan`, `_plan` |
| `split`, `join` | a pair: split into parts, and put back together with nothing lost | `split`, `join` |
| `reorder` | the same work on each layer: a source, a run, a command | `reorder`, `Run.reorder`, `CommandFiles.reorder` |
| `write` | the pair of `read`: to bytes or to the disk | `SourceFile.write`, `CommandFiles.write` |

A preposition in a name has one meaning, and stands only where the types do not tell how the name and its argument go
together:

| Preposition | Means | Example |
| --- | --- | --- |
| `x_of(y)` | made of `y` alone; cheap and pure | `statement_of`, `preset_of`, `reads_of` |
| `x_for(y)` | chosen for `y` among those the object holds | `order_for`, `rule_for`, `for_file` |
| `from_x` | a constructor that takes its object from `x`; in a function, where it counts from | `Reordered.from_plans`, `path_from_root` |
| `x_in(y)` | found inside `y` | `violations_in`, `_names_in`, `_table_in` |
| `with_x`, `without` | a copy with something laid in, or taken out | `_with_presets`, `SourceFile.without` |
| `x_by_y`, `XByY` | an index keyed by `y` | `PartsByLine`, `builtin_groups_by_name` |
| `as_x` | the same data in another form | `_as_json` |

A name holds one preposition at most, and never is one: `has_ordnung_code`, not `names_code_of_ordnung`. What costs, a
search of the disk, a sort or an error, takes a verb of the table above, never `x_of`.

## How to add

**A built-in group.** Add a `BuiltinGroup` to `domain/groups.py`, under its parent, and put it in `MODULE_GROUPS` or
`CLASS_GROUPS`; add it to the private variants if a member of it may have a private name. Add a case to
`tests/test_groups.py` and a line to `docs/reference/groups.md`.

**A safety rule.** Add a rule to `domain/rules.py`: a callable that takes a body and yields the constraints it keeps,
with a `Reason` that says why. List it in `safety_rules` of the same module, for the kinds of body it keeps. Add a
case to `tests/cases` that would break without it, and a row to `docs/reference/safety.md`.

**A preset.** Add a member to `Preset` in `config/schema.py` and its tables to `preset_of` in `config/presets.py`.
Write it out in `docs/presets.md`: a test checks the page against the code.

**A key of the config.** Add a field to the table it belongs to in `config/schema.py`, with its default; read it where
it is used, through `FileSettings` in `config/builder.py`. Add it to `docs/reference/keys.md`, to the full config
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
