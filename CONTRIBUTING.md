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

## Where to make a change

Start with the behavior you want to change. The CLI and the language server use the same
engine. Keep Click, editor messages and file writes at the edges.

| Change | Start here |
| --- | --- |
| Flags, exit status, terminal output | `cli/commands.py`, `cli/options.py`, `cli/report.py` |
| Editor requests and edits | `lsp.py` |
| Shared rule codes, messages and source positions | `diagnostics.py` |
| File batches, cache eligibility and formatter calls | `run.py` |
| Directory traversal, stored digests, external commands | `adapters/` |
| TOML and file-specific settings | `config/` |
| Analysis of one source, including suppression comments | `reorder.py` |
| Parsing, dependencies, comments and spacing | `source/` |
| Type aliases and known local ancestors | `source/annotations.py` |
| Declaration kinds for ordinary classes and models | `domain/roles.py` |
| Group selection and ranking | `domain/groups.py`, `domain/order.py` |
| Protecting dependencies and declaration order | `domain/rules.py`, `config/integrations/` |
| Deciding the order of one body | `domain/planner.py`, `domain/sorting.py` |
| Explaining moves and constraints | `domain/plan.py` |

`just check` enforces the import directions in `pyproject.toml`. The domain can plan a
reordering without importing the parser, reading a configuration file or knowing which
command requested it.

### Trace one file

1. `ConfigLoader` finds the closest configuration or uses the one given by `--config`.
   During traversal, `FileSelection` asks for a filter for each directory.
2. `ConfigFile.resolve_for(path)` selects the matching overrides. `ConfigResolver` expands
   them in declaration order and caches each combination for that configuration.
   `compile_settings` builds the engine's `Settings`. Both execution and `--show-settings`
   use this result.
3. `Run.reorder_files` checks settings and formatters before processing batches.
   `Run.reorder_source` accepts bytes from stdin or the editor.
4. `reorder` reads the source, plans each body and returns a `ReorderResult`. A `Body`
   represents a module or class. A `Part` contains a movable `Member` or a fixed `Barrier`.
   The planner decides the permutation. A `Plan` explains moves and constraints on demand.
5. `FileResult` keeps the original bytes, analysis and final output. Only unchanged files
   without diagnostics qualify for the clean cache. The CLI waits for analysis to finish
   before writing changes. The language server returns edits to the client.

### Configuration vocabulary

- `Config` and the other `*Config` types in `schema.py` describe TOML. Keep external key
  names stable when changing Python names.
- `resolve` in `resolver.py` combines the preset, project and file overrides.
  `ResolvedConfig.to_toml()` exports the effective settings for one file.
- `validation.py` checks definitions and references. `compiler.py` builds domain objects.
  Report invalid settings with `ConfigValidationError` and a dotted key. The loader
  adds the file path when it reports a `ConfigError`.

## How to add

**A built-in group.** Add a `BuiltinGroup` to `domain/groups.py`, under its parent, and put it in `MODULE_GROUPS` or
`CLASS_GROUPS`; add it to the private variants if a member of it may have a private name. Add a case to
`tests/test_groups.py` and a line to `docs/reference/groups.md`.

**A safety rule.** Add a rule to `domain/rules.py`: a callable that takes a body and yields the constraints it keeps,
with a `Reason` that says why. List it in `safety_rules` of the same module, for the kinds of body it keeps. Add a
case to `tests/cases` that would break without it, and a row to `docs/advanced/safety.md`.

**A preset.** Add a member to `Preset` in `config/schema.py` and its tables to `PRESETS` in `config/presets.py`.
Add a selection example to `docs/reference/presets.md`.

**A built-in class order.** Add its name to `BuiltinOrder` in `domain/member.py` and
define a `BuiltinClassOrder` in `config/integrations/`. Register it in `BUILTIN_ORDERS`.
For a layout alone, supply the matching rule and groups. For simple field detection
pass a module-level function to `FieldSemantics` so the settings can cross a process
boundary. For decisions that need the enclosing class, implement `ClassSemantics.role_of`.
Return `None` for ordinary declarations. Keep model-specific constraints with this
decision. A user-selected layout can change placement while these constraints still apply.
For order-sensitive constructs, add a trusted example to `tests/test_semantics.py`.
It checks permutations against Python itself and formats each result a second time.
Choose which presets enable it in `config/presets.py`.
Add an annotated example to `docs/examples` and link it from the index. The tests compare the
example labels with the groups selected by the engine.

**A configuration key.** Define the field and default in `config/schema.py`.
If overrides support it, specify how they combine in `config/resolver.py`.
Test the effective value with `--show-settings` and the behavior with a real source file.
Update the [configuration reference](docs/reference/configuration.md).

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
