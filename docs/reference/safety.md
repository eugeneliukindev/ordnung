# What ordnung never moves

ordnung orders the members of a module and of every class. The body of a function stays as it is.

| Rule | Examples |
| --- | --- |
| what a member depends on at import stays above it | a base class, a decorator, a default value, an annotation evaluated at import, a function called at import |
| some members keep their order among themselves | fields, imports, definitions under a decorator outside `safe-decorators`, assignments that call something but a [`logger`](groups.md), and imports with those: `glide = pytest.importorskip("glide")` stays above the imports below it |
| what binds a name stays below what reads the name at import as it was before | `@property` above a method named `property` reads the built-in; moved below it, it would read the method |
| the docstring and `from __future__` stay first | a string elsewhere is no docstring |
| `_generate_next_value_` and `_ignore_` stay above the members of their Enum | `auto()` calls the first by no name; `_ignore_` set after a name it lists is an error |
| a call given `__name__` never moves up, but a [`logger` or an `app`](groups.md) | `__getattr__ = getattr_migration(__name__)` may import its own module, which depends on all above it; `logging.getLogger(__name__)` only names a logger, `Flask(__name__)` only finds its files |
| what a class calls of its own body at import counts | `tokens = [rule(1)]` runs `rule`, and the class depends on all `rule` reads |
| nothing passes a barrier | a bare call, `del`, `assert`, `X += ...`, an `if` or `for` of a module, a name defined twice, `# ordnung: off`, a member under `# noqa` of ordnung |
| some members move together | a comment right above a member, an `@overload` and its implementation, a property and its setter, an attribute and its docstring |

!!! note

    The annotations of fields always count, as pydantic reads them as the class is made; and so do those of a function
    under a decorator outside `safe-decorators`, as a route of FastAPI reads them. A quoted annotation, and a name
    imported under `if TYPE_CHECKING:`, depend on nothing at import.

## Known limits

- A class that registers its subclasses in order, through `__init_subclass__` or a metaclass, shows nothing ordnung
  can see: keep such classes in place with `# ordnung: off`.
- A name read through `globals()`, `getattr(sys.modules[__name__], ...)` or `exec` at import is a dependency ordnung
  cannot see.
- A base class, an enum or a model is told inside the file only. A wrong guess puts a member in another group, but
  never breaks the code.
- `lazy import` of Python 3.15 is a barrier for now.
- A `.pyi` stub is ordered as a module is, with its dependencies kept.
- ordnung reads about ten files a second on one core, and runs the files in parallel, a process on each core.

!!! caution

    Every member moved changes the lines below it: a traceback, `git blame` and a coverage report point to new lines.
    Make the first run over a project a commit of its own, and name it in `.git-blame-ignore-revs`.
