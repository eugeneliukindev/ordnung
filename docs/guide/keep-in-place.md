# Keep in place

ordnung keeps in place by itself what the code needs where it is: see [What ordnung never moves](../reference/safety.md).
Here is how to keep more.

## Config

```toml
[tool.ordnung]
section-comments = "barrier" # "barrier" | "attach"
extend-safe-decorators = ["app.cache.memoize", "app.signals.*"]
extend-registering-bases = ["app.plugins.Plugin"]
```

## Comments in the code

A comment keeps code where it is, from one member to the whole file. Such code is a barrier: it stays, and no member
moves past it.

| Comment | Where | Keeps in place |
| --- | --- | --- |
| `# noqa: ORD002`, or `# noqa` | at the end of the line of a member: its `def`, `class`, assignment, or a decorator | that member; `ORD001` for a member of a module, `ORD002` of a class |
| `# ordnung: off` ... `# ordnung: on` | on lines of their own, in a module or a class | the members between; with no `on`, those to the end of the body: `off` as the first line of a class keeps all of its members |
| `# ordnung: skip-file` | on a line of its own | the file |

=== "Without the comment"

    ```python
    class Order:
        @property
        def total(self):
            return 0

        def save(self):
            pass
    ```

    `ordnung format` puts the property `total` above the method `save`.

=== "With `# noqa`"

    ```python
    class Order:
        def save(self):
            pass

        @property
        def total(self):  # noqa: ORD002 - the total reads best below save
            return 0
    ```

    `ordnung check` reports nothing about `total`, and `ordnung format` leaves it below `save`.

- `# noqa` alone keeps the member, and with codes it keeps it when one of them is
  of ordnung, as `# noqa: E501, ORD002`. A `# noqa` with the codes of other linters alone, as `# noqa: E501`, leaves
  the member to ordnung.
- `# ordnung: off` and `# ordnung: on` go above a member, on their own lines.
- A comment that does nothing is reported: `ORD003` for `# ordnung: <word>` of a word ordnung does not know, as a
  misspelt `# ordnung: of`, and `ORD004` for a `# noqa` naming a code of ordnung where the members would stay as they
  are without it.

??? example "`# ordnung: off` and `# ordnung: on`"

    === "Without the comments"

        ```python
        def load(path):
            return path.read_text()


        def save(path):
            path.write_text("")


        def dump(path):
            return path.read_text()


        def _parse(text):
            return text.split()
        ```

        The private `_parse` goes below the public functions.

    === "With them"

        <!-- fmt:off -->
        ```python
        def load(path):
            return path.read_text()

        # ordnung: off
        def _parse(text):
            return text.split()


        def save(path):
            path.write_text("")
        # ordnung: on


        def dump(path):
            return path.read_text()
        ```
        <!-- fmt:on -->

        `_parse` and `save` stay as written, and `dump` does not pass them.

!!! note "With ruff"

    ruff takes a code it does not know in a `# noqa` for a mistake, and `ruff check --fix` may take it out. Tell ruff
    that the codes of ordnung are another linter's:

    ```toml
    [tool.ruff.lint]
    external = ["ORD"]
    ```

## `section-comments`

```toml
[tool.ordnung]
section-comments = "attach"
```

What a comment does that a blank line parts from the member below it. Its text does not count, only the blank
line: `# --- helpers ---`, `# ===== ffds =====` and `# x` are the same.

| Value | The comment |
| --- | --- |
| `"barrier"` | heads a section: it stays, and no member passes it; the default |
| `"attach"` | moves with the member below it |

A comment right above a member, with no blank line between, always moves with it; so does a comment at the end of a
line.
The lines above the first statement of a module, as a license or `#!`, head the file and stay at its top.

=== "A blank line below"

    <!-- fmt:off -->
    ```python
    # ----------- helpers -----------

    def _parse(): ...
    ```
    <!-- fmt:on -->

    A section, with `"barrier"`: the comment stays, and `_parse` moves only inside its section.

=== "No blank line below"

    ```python
    # ----------- helpers -----------
    def _parse(): ...
    ```

    Part of `_parse`: the comment moves with it, whatever `section-comments` says.

=== "Both"

    <!-- fmt:off -->
    ```python
    # ----------- helpers -----------

    # rounds to cents
    def _parse(): ...
    ```
    <!-- fmt:on -->

    The comment above the blank line heads a section; the one right above `_parse` moves with it.

??? example "One module with each value"

    The public functions go above the private ones, and a section comment stands in the middle.

    === "Before"

        <!-- fmt:off -->
        ```python
        def _round(price):
            return round(price, 2)


        def total(prices):
            return _round(sum(prices))

        # --- discounts ---


        def _cap(percent):
            return min(percent, 50)


        def discount(price, percent):
            return _round(price * (100 - _cap(percent)) / 100)
        ```
        <!-- fmt:on -->

    === "barrier"

        <!-- fmt:off -->
        ```python
        def total(prices):
            return _round(sum(prices))


        def _round(price):
            return round(price, 2)

        # --- discounts ---


        def discount(price, percent):
            return _round(price * (100 - _cap(percent)) / 100)


        def _cap(percent):
            return min(percent, 50)
        ```
        <!-- fmt:on -->

        Each section is ordered on its own: no function passes the comment.

    === "attach"

        <!-- fmt:off -->
        ```python
        def total(prices):
            return _round(sum(prices))


        def discount(price, percent):
            return _round(price * (100 - _cap(percent)) / 100)


        def _round(price):
            return round(price, 2)


        # --- discounts ---


        def _cap(percent):
            return min(percent, 50)
        ```
        <!-- fmt:on -->

        The module is ordered as a whole, and the comment moves down with `_cap`, the member below it.

## `safe-decorators`

```toml
[tool.ordnung]
extend-safe-decorators = ["app.cache.memoize", "app.signals.*"]
```

Definitions under a decorator keep their order among themselves, as the decorator may register them, as a route of a
web framework does. A decorator in `safe-decorators` registers nothing, so its definitions move freely.

| Key | Value | Default |
| --- | --- | --- |
| `safe-decorators` | globs of full names; replaces the list | [the default list](../reference/keys.md#the-default-config) |
| `extend-safe-decorators` | adds to it | `[]` |

A full name goes through the imports: `@cache` after `from functools import cache` is `functools.cache`.

=== "Not listed"

    ```python
    from app import cache


    @cache.memoize
    def _rates():
        return {}


    @cache.memoize
    def price(code):
        return _rates()[code]
    ```

    `@cache.memoize` may register what it decorates, so `price` stays below `_rates`.

=== "In `extend-safe-decorators`"

    ```python
    from app import cache


    @cache.memoize
    def price(code):
        return _rates()[code]


    @cache.memoize
    def _rates():
        return {}
    ```

    The public `price` goes above the private `_rates`.

## `registering-bases`

```toml
[tool.ordnung]
extend-registering-bases = ["app.plugins.Plugin"]
```

Some base classes register their subclasses in the order they are defined, as a model of Django is registered in its
app: the order shows in the migrations and wherever the models are listed. The classes of a base in
`registering-bases` keep their order among themselves.

| Key | Value | Default |
| --- | --- | --- |
| `registering-bases` | globs of full names; replaces the list | `["django.db.models.Model", "sqlalchemy.orm.DeclarativeBase"]` |
| `extend-registering-bases` | adds to it | `[]` |

A class counts when one of its bases is listed, or when it inherits from a class of the same file that counts:
`class Artist(Stamped)` counts when `Stamped` is a model. A base imported from another file is not followed.

=== "Listed, the default"

    ```python
    from django.db import models


    class Stamped(models.Model):
        created = models.DateTimeField()


    class Artist(Stamped):
        name = models.CharField(max_length=100)


    class Author(models.Model):
        name = models.CharField(max_length=100)


    AuthorManager = Author.objects
    ```

    The models keep their order, and `AuthorManager` stays below the model it needs.

=== "`registering-bases = []`"

    ```python
    from django.db import models


    class Author(models.Model):
        name = models.CharField(max_length=100)


    AuthorManager = Author.objects


    class Stamped(models.Model):
        created = models.DateTimeField()


    class Artist(Stamped):
        name = models.CharField(max_length=100)
    ```

    `AuthorManager` is a variable, which goes above the classes, and takes `Author`, which it needs, up with it.

## See also

- [What ordnung never moves](../reference/safety.md): what stays in place with no comment and no key.
- [Keys](../reference/keys.md): every key and its default.
