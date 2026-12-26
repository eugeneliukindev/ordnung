# Dependencies and safety

Use `ordnung groups FILE` to see which constraint kept a member in place.
These checks apply even when you change the preset, choose `sort = "name"` or set `builtin = []`.

## Declaration order

Within a class, ordnung preserves the relative order of annotated attributes,
recognized fields and enum members. This includes annotations such as `ClassVar`,
`InitVar` and `KW_ONLY`. Methods can still move around these declarations.

```python
from dataclasses import KW_ONLY, dataclass


@dataclass
class Order:
    number: int
    _: KW_ONLY
    discount: int = 0
```

Here `Order(42, discount=5)` is valid. Moving `discount` above `_` would also allow
`Order(42, 5)` and change the constructor's public interface. The marker stays between
the two fields even though it belongs to a different group.

In an enum, an assignment with a value can declare a member even if annotated
with `ClassVar`. The same applies to a function or nested class wrapped by
`@enum.member`. For compatibility with Python 3.12, ordnung also keeps bare nested
classes in their original position relative to enum members on every target.
It recognizes literal strings and collections of names in `_ignore_`.
It does not evaluate expressions to discover ignored names.

## Preserve an import-time dependency

```python
def default_limit():
    return 10


LIMIT = default_limit()
```

`LIMIT` belongs to `constant`, but the assignment needs `default_limit` immediately.
The function stays above it.

| Constraint | Examples |
| --- | --- |
| Keep dependencies above their readers | Base classes, decorators, default arguments and evaluated annotations |
| Preserve the meaning of an earlier name | A later method called `property` must not shadow the built-in used by `@property` above it |
| Preserve declaration sequence | Fields including annotated special names, imports, possible registrations and assignments with calls other than recognized loggers |
| Respect Python's required order | Docstrings, future imports, `_ignore_` and `_generate_next_value_` in enums |
| Keep related definitions together | Adjacent overloads, property setters, attached comments and attribute docstrings |
| Do not cross a barrier | Standalone calls, `del`, `assert`, augmented assignments, control flow, repeated bindings and skip comments |

A call with `__name__` can import the module currently being initialized. It stays below earlier
members unless recognized as a logger or application. A call in a class body also depends on the
names read by the function it runs.

Field annotations and signatures under unknown decorators may be inspected at definition time.
Quoted annotations and imports behind `TYPE_CHECKING` do not create the same dependency.

## Skip code

```python
class Order:
    def register(self):  # noqa: ORD002
        ...

    # ordnung: off
    second = 2
    first = 1
    # ordnung: on
```

- Use `# noqa: ORD001` for a module member and `# noqa: ORD002` for a class member.
  A bare `# noqa` also pins a member. One suppression protects a complete
  overload group or property. `ORD004` checks whether removing a specific
  suppression would change the resulting order, including where each member lands.
- Use `# ordnung: off` and `# ordnung: on` on separate lines. Without `on` the block ends with the body.
- Put `# ordnung: skip-file` on its own line to skip a file. Inside a string
  this is ordinary text. If parsing fails, ordnung falls back to checking the
  lines as written so you can still skip an incomplete file.

## Comments and registration

=== "pyproject.toml"

    ```toml { .copy }
    [tool.ordnung]
    section-comments = "barrier"
    extend-safe-decorators = ["app.cache.memoize"]
    extend-registering-bases = ["app.plugins.Plugin"]
    ```

=== "ordnung.toml / .ordnung.toml"

    ```toml { .copy }
    section-comments = "barrier"
    extend-safe-decorators = ["app.cache.memoize"]
    extend-registering-bases = ["app.plugins.Plugin"]
    ```

A blank line after a section comment creates a boundary by default.
Choose [`section-comments = "attach"`](../reference/configuration.md#section-comments)
to move it with the following member. A module header stays at the top even if the first
function moves.

Unknown decorators can register definitions in sequence. Only add a decorator to
[`extend-safe-decorators`](../reference/configuration.md#extend-safe-decorators) if its application order is irrelevant.
List base classes that register subclasses in
[`extend-registering-bases`](../reference/configuration.md#extend-registering-bases). The defaults include Django's `Model` and
SQLAlchemy's `DeclarativeBase`. Add your own intermediate base when needed.

## Known limits

- Analysis is local to the file. It cannot infer all ancestry, dynamic registration, `globals()`,
  `exec` or arbitrary attribute lookups. [Match a project base](orders.md) or pin sensitive code.
- Overload detection understands `overload` and `module.overload` by spelling. An alias like `ov` can hide it.
- A deeper `.gitignore` cannot undo an exclusion above it. Global ignore files and `.git/info/exclude`
  are outside discovery.
- Stubs follow module rules. The language server receives UTF-8 editor text.
- A formatter can change whitespace beyond the reordered block. Review the diff and run your tests.

## Tested on real code

The corpus check formats copies of ten Python libraries with each of the three presets.
It verifies that a second pass makes no changes and that modules which imported before
formatting still import afterwards. Run your own tests to check application behavior.
