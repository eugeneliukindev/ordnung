# Contributing

Thanks for your help. You need [uv](https://docs.astral.sh/uv/) and [just](https://just.systems/).

```sh { .copy }
just install   # every dependency group
just fmt       # order the members, format the code and fix what ruff can
just check     # the linters, the type checkers and the dependencies
just test      # every test, with coverage
just nox tests  # the test suite on each supported Python
just nox corpus # format copies of ten libraries with every preset
just docs       # build the site and treat warnings as errors
just docs-links # check links in the README and documentation
just docs-serve # preview the current manual with live reload
```

`uv run prek install` runs the checks before each commit.

A release goes out when a release is published on GitHub with a tag such as `v1.2.3`: the version in `pyproject.toml`
must match the tag, and every check must pass first.

## Publish documentation

Pull requests and pushes to `main` build the manual and check links. After a stable release
reaches PyPI, the release workflow publishes the same tag's `site/` to GitHub Pages.
Keep the version in `site_name` in `zensical.toml` in sync with `pyproject.toml`.

## Write documentation

Use the tutorial for one project readers can follow from start to finish. Explain a rule
in Concepts and show how to change it in Configuration. Put exact keys, defaults, values
and diagnostic codes in Reference. Link to the entry when another page needs the same detail.

Show Python formatting examples in **Before**, **After**, **Diff** tabs, in that order.
For `check` and `groups`, pair the command with its actual output. Keep standalone TOML
examples next to the setting they configure.

Use the same sequence on framework pages. Explain detection and activation, show the
default order and groups, then give a formatting example and an annotated class.
Finish with limitations and related settings. Link group names from the
[framework index](../reference/framework-groups.md) to their owning pages.

Use two tabs for settings. Show `pyproject.toml` first and share one standalone example
between `ordnung.toml` and `.ordnung.toml`. Link each setting to its heading in
[Settings](../reference/configuration.md). Describe the effect, then show **Default value**, **Type** and
**Example usage**. Separate literal choices with `|`. Mark new or changed behavior
with its first release and link to the changelog or migration guide. Reserve a
deprecation notice for a feature with an announced replacement.

## Test an example

For an ordering change, put `input.py` and `expected.py` in one directory under
`tests/cases/`. Add `ordnung.toml` there for a custom order. The suite checks the expected
result and a second pass. For the manual, use a `docs-` directory and include the files as snippets.
Save the output of `ordnung format --diff --quiet FILE` as `change.diff` with trailing
spaces removed. The CLI test compares the patch and checks that the preview leaves the file intact.

Add `{ .copy }` to the opening fence for a command, configuration or file readers need
to save. Leave the button off terminal output, diffs and formatted results.

## Where to make a change

The CLI and the language server share the same engine. Paths below are relative to
`src/ordnung/_internal/`.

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
| Immutable declarations, class owners and dependency edges | `ir/` |
| Field and class variable recognition | `domain/semantics.py`, `integrations/` |
| Group and class filters shared by TOML and integrations | `layout.py` |
| Group selection and ranking | `domain/groups.py`, `domain/order.py` |
| Protecting dependencies and declaration order | `domain/rules.py`, `integrations/` |
| Deciding the order of one body | `domain/planner.py`, `domain/sorting.py` |
| Explaining moves and constraints | `domain/plan.py` |

`just import-linter` checks the boundaries defined in `pyproject.toml`. The reader owns
`ast` and `tokenize`. The intermediate representation (`ir/`), domain and integrations
work without either library. An integration can use domain rules and the shared filter
types in `layout.py`. The compiler connects those definitions to the user's settings.

### Trace one file

```mermaid
flowchart TD
    CLI[CLI] --> Run
    LSP[Language server] --> Run
    Run --> Reader[Read Python source]
    Reader --> IR[Declarations and dependencies]
    IR --> Planner
    Config[Resolved settings] --> Planner
    Integrations[Framework rules] --> Planner
    Planner --> Plan[Member order and reasons]
    Plan --> Diagnostics
    Plan --> Writer[Rewrite source]
```

The diagram shows the shared path. Three details matter when changing it.

- **Configuration.** `ConfigLoader` finds a configuration per directory. `ConfigResolver`
  caches each combination of overrides, so files with the same settings reuse a planner.
- **Planning.** `Planner.analyze` classifies members and records constraints. `Planner.plan`
  chooses a legal sequence. For example, `TestStatus(Enum)` can use the pytest layout
  while retaining the original order of enum values.
- **Writing.** `SourceFile.write` checks that the same nonblank lines remain and parses
  the new source. The CLI finishes analysis before writing files. The language server
  returns edits to the client.

## How to add

**A built-in group.** Define a `BuiltinGroup` in `domain/groups.py`. Put it after its parent
in `MODULE_GROUPS` or `CLASS_GROUPS`. Add private variants if appropriate. Test the match
in `tests/test_groups.py` and update the matching reference table.
Include each new group in the tree, configuration and annotated Python example for
the [module](../examples/module.md) or [class](../examples/class.md).

**A safety rule.** For a general rule, add a callable in `domain/rules.py` that takes a
`Body` and yields constraints with a `Reason`. Register it in `safety_rules` for the
affected scopes. A rule specific to one model belongs in its integration instead.
Add a regression case in `tests/cases` and describe the [safety guarantee](../advanced/safety.md).

**A preset.** Add a member to `Preset` in `config/schema.py` and its tables to `PRESETS` in `config/presets.py`.
Show the selection and the expanded orders, groups and automatic matches in [Presets](../reference/presets.md).

**A built-in class order.** To handle one project's naming convention, start with a
[named order](../advanced/orders.md). To ship support for a framework, define an
`Integration` in its own file under `integrations/`.

1. Describe the match, groups and preferred order. See `pytest.py` for a layout alone.
   Use `order=None` to follow the user's general class order.
2. For simple field detection, pass a module-level function to `FieldSemantics` as in
   `django.py`. Worker processes can then deserialize the compiled settings. For decisions
   that need the enclosing class, implement `ClassSemantics.role_of`. Return `None` to use
   ordinary declaration rules. Keep model-specific constraints beside this decision as
   in `enumeration.py`.
3. Add the name to `BuiltinOrder` and register the integration in `BUILTIN_ORDERS` in
   `integrations/__init__.py`. The first recognized model supplies the semantics even when
   a different layout wins. Set `recognize_model=False` for ambiguous matches such as
   SQLAlchemy's `Base`. Choose which presets enable the layout in `config/presets.py`.
4. Exercise declaration permutations in `tests/test_semantics.py`. Check the behavior
   with a custom layout and format the output a second time. Add an annotated example
   to `docs/examples/<order-name>.md`. Link it from the [index](../examples/index.md)
   and the navigation in `zensical.toml`. Tests compare its labels with the groups
   selected by the engine.

**A configuration key.** Define the field and default in `config/schema.py`.
If overrides support it, specify how they combine in `config/resolver.py`.
Test the effective value with `--show-settings` and the behavior with a real source file.
Update the [configuration reference](../reference/configuration.md).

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
