# What ordnung never moves

ordnung orders the members of a module and of every class. The body of a function stays as it is.

| Rule | Examples |
| --- | --- |
| what a member depends on at import stays above it; when its own group comes later, it goes right above that member | a base class, a decorator, a default value, an annotation evaluated at import, a function called at import |
| some members keep their order among themselves | fields, and an annotated special name among them, as `__dunder__: int`, which attrs and dataclasses take for a field; imports, definitions under a decorator outside `safe-decorators`, the classes of a base in [`registering-bases`](../guide/keep-in-place.md#registering-bases), assignments that call something but a [`logger`](groups.md), and imports with those: `glide = pytest.importorskip("glide")` stays above the imports below it |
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

??? example "Fields keep their order, a special name among them"

    ```python
    import attr


    @attr.s(auto_attribs=True)
    class NameCase:
        public: int
        _private: int
        __dunder__: int
    ```

    === "ordnung leaves it"

        The class stays as written: attrs takes `__dunder__` for its third field, so `NameCase(1, 2, 3)` sets
        `__dunder__` to 3.

    === "If `__dunder__` moved up"

        ```python
        @attr.s(auto_attribs=True)
        class NameCase:
            __dunder__: int
            public: int
            _private: int
        ```

        Its group, `dunder-variable`, comes before the fields, but moved there it would be the first field:
        `NameCase(1, 2, 3)` would set `__dunder__` to 1. ordnung keeps it among the fields instead.

## Known limits

- A class that registers its subclasses in order, through `__init_subclass__` or a metaclass, shows nothing ordnung
  can see: list it in [`registering-bases`](../guide/keep-in-place.md#registering-bases), as the models of Django and
  of SQLAlchemy are by default. Through a base of another file a class is not told: list that base as well.
- The comments above the first statement of a module stay at its top, as a license does, even when they touch that
  statement: a comment meant for a function that is first in the file stays when the function moves. Below the
  docstring of the module, the comment moves with the function.
- A name read through `globals()`, `getattr(sys.modules[__name__], ...)` or `exec` at import is a dependency ordnung
  cannot see.
- A base class, an enum or a model is told inside the file only. A wrong guess puts a member in another group, but
  never breaks the code.
- A `.pyi` stub is ordered as a module is, with its dependencies kept; a `lazy import` of Python 3.15 is an import
  as any other.
- An `@overload` goes with its implementation by the name written: `overload` or `<module>.overload`. An alias, as
  `from typing import overload as ov`, is not followed.
- Each `.gitignore` is read on its own: a `!pattern` in a deeper one cannot take back what one above ignores. The global
  `.gitignore` and `.git/info/exclude` are not read; list what they ignore in `extend-exclude`.
- The language server reads the text of the editor as UTF-8, whatever `# -*- coding -*-` the file names.
- A class whose order matters in a way ordnung cannot see, as one a framework reads through `__dict__`: match it by its
  decorator, base or metaclass in [an order of its own](../guide/some-classes.md#a-class-kept-as-written) with
  `group-order = ["*"]`, and nothing in it moves.
- Code nested deeper than some ten thousand levels, deeper than any written by hand, is an error of its file: the
  other files go on.
- ordnung reads about seventy files of some 650 lines a second on one core, and runs the files in parallel, a process on
  each core.

## Tested on real code

As of December 2026, ordnung reordered the default branch of each project below with each of the three presets: 92 747
files, 34 401 of them reordered with the default preset. Every file it changed still compiles and holds the same
tokens, a second run changes nothing, and `check` names the files `format` changes.

aiocache, aiogram, aiohttp, airflow, alembic, ansible, asyncpg, attrs, black, cachetools, cashews, celery, click,
django, django-modern-rest, django-rest-framework, dogpile.cache, fastapi, flask, home-assistant, httpx, hypothesis,
ipython, jinja, langchain, langgraph, limits, litestar, marshmallow, mongo-python-driver, msgspec, mypy, netbox,
networkx, opentelemetry-python, pandas, peewee, pip, poetry, poetry-core, prefect, psycopg, pydantic,
pydantic-settings, pylint, pytest, redis-py, requests, rich, saleor, scikit-learn, scrapy, sentry, sqlalchemy, sqlmodel,
starlette, sympy, tenacity, textual, tornado, transformers, typer, uvicorn, valkey-glide, wagtail, werkzeug, zulip.

The test suites below ran before and after the default preset reordered the project, its tests too: each test ended
the same both times.

| Project | Tests |
| --- | --- |
| django | 20 118 |
| networkx | 9 290 |
| langgraph, its prebuilt and checkpoint packages | 3 668 |
| langchain-core, langchain, text-splitters | 4 306 |
| ipython | 2 872 |
| click | 2 653 |
| alembic | 2 141 |
| tornado | 1 954 |
| typer | 1 666 |
| pydantic-settings | 1 564 |
| attrs | 1 432 |
| marshmallow | 1 195 |
| werkzeug | 1 016 |
| rich | 981 |
| jinja | 911 |
| requests | 635 |
| sqlmodel | 331 |

The tests of pylint check the lines of its sample files, which reordering moves: those fail, and only those.

!!! caution

    Every member moved changes the lines below it: a traceback, `git blame` and a coverage report point to new lines.
    Make the first run over a project a commit of its own, and name it in `.git-blame-ignore-revs`.
