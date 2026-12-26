# Built-in groups

Use `module.order` to position a class in a file. Use `class.order` to position members
inside the class. Each scope has its own set of groups.

## How to read the hierarchy

A parent group includes its children. For example, these are two branches of the
[class tree](../examples/class.md#class-groups).

```text
method
|-- property
|   +-- private-property
|       +-- mangled-property
+-- dunder-method
    |-- initialization
    +-- representation
```

Follow `__str__` from `method` through `dunder-method` to `representation`.
The most specific group you list gets the method, even if its parent comes first.

| `class.order` | Where `__str__` goes |
| --- | --- |
| `["method"]` | `method` with all other methods |
| `["method", "dunder-method"]` | `dunder-method` with `__init__` and other special methods |
| `["method", "dunder-method", "representation"]` | `representation` with `__repr__` and other display methods |

The tree shows membership. Your `order` sets the sequence. Use a
[nested order](../advanced/nested-orders.md) when you want to sort subgroups within one block.

## Name variants

A private variant accepts `_x` and `__x`. Classes also have mangled variants for `__x` only.
When both variants are listed, `__x` belongs to the mangled group. A blank cell means
there is no separate variant for this kind. Read the last column from left to right.
For example, `property -> private-property -> mangled-property` is one branch.

The [optional fallbacks](../tutorial/order.md#optional-fallbacks) `private` and `mangled`
span several groups and cannot be used as `kind` filters. Integration-specific names like
`validator` belong to the [named order](../advanced/orders.md) that defines them.

## The groups of a module

The [module tree](../examples/module.md#module-groups) starts with `docstring`, `import`,
`variable`, `class`, `function` and `main-block`. Each table below a single group starts
with that group and lists its direct children. Deeper branches have their own headings.

### `import`

| Group | Matches | Name variants |
| --- | --- | --- |
| `import` | imports, and an `if` or a `try` of imports only |  |
| `future-import` | `from __future__ import ...` |  |
| `type-checking` | `if TYPE_CHECKING:` |  |

### `variable`

| Group | Matches | Name variants |
| --- | --- | --- |
| `variable` | Module assignments such as `cache = {}` | `private-variable` |
| `dunder-variable` | `__all__`, `__version__`, `__author__` |  |
| `type-alias` | `type X = ...`, `X: TypeAlias = ...`, `X = Union[...]` and the like | `private-type-alias` |
| `constant` | `UPPER_CASE` or `Final` | `private-constant` |
| `alias` | `parse = _parse` referring to another module definition | `private-alias` |
| `logger` | `logging.getLogger(...)`, `structlog.get_logger(...)` | `private-logger` |
| `app` | `FastAPI()`, `APIRouter()`, `Flask()`, `Blueprint()`, `Starlette()`, `Litestar()`, `Celery()`, `typer.Typer()` and the like | `private-app` |

#### `variable` -> `type-alias`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `type-parameter` | `TypeVar`, `ParamSpec`, `TypeVarTuple` | `private-type-parameter` |
| `new-type` | `X = NewType("X", int)` | `private-new-type` |

### `class`

| Group | Matches | Name variants |
| --- | --- | --- |
| `class` | Class definitions, including the specialized kinds below | `private-class` |
| `protocol` | a subclass of `Protocol` | `private-protocol` |
| `enum` | A subclass of `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag` | `private-enum` |
| `exception` | a base matching `*Error`, `*Exception` or `*Warning` | `private-exception` |
| `typed-dict` | a subclass of `TypedDict`, `X = TypedDict("X", {...})` | `private-typed-dict` |
| `named-tuple` | a subclass of `NamedTuple`, `X = namedtuple("X", ...)` | `private-named-tuple` |
| `dataclass` | `@dataclass`, `@attrs.define` and the like | `private-dataclass` |
| `abstract-class` | a subclass of `ABC`, or of `metaclass=ABCMeta` | `private-abstract-class` |
| `metaclass` | a subclass of `type`, `ABCMeta` or `EnumType` | `private-metaclass` |

### `function`

| Group | Matches | Name variants |
| --- | --- | --- |
| `function` | functions, sync and async | `private-function` |
| `dunder-function` | a function named `__x__`, such as `__getattr__` or `__dir__` |  |
| `fixture` | `@pytest.fixture` or `@pytest_asyncio.fixture` |  |
| `test` | `test*`, as pytest finds them |  |
| `endpoint` | `@app.get(...)`, `@router.post(...)`, `@app.route(...)`, `@click.command()`, `@app.task`, `@plugin.hookimpl` and the like | `private-endpoint` |
| `deprecated` | `@deprecated(...)` of `warnings`, `typing_extensions` and the like | `private-deprecated` |

### `docstring` and `main-block`

| Group | Matches | Name variants |
| --- | --- | --- |
| `docstring` | the docstring of the module |  |
| `main-block` | `if __name__ == "__main__":` |  |

## The groups of a class

The [class tree](../examples/class.md#class-groups) starts with `docstring`, `attribute`,
`nested-class` and `method`. For example, `field` belongs to `attribute` and `property` belongs to `method`.

### `method`

| Group | Matches | Name variants |
| --- | --- | --- |
| `method` | Instance methods and all method subgroups | `private-method`, `mangled-method` |
| `property` | `@property` with its setter and deleter, `@cached_property` | `private-property`, `mangled-property` |
| `classmethod` | `@classmethod` | `private-classmethod`, `mangled-classmethod` |
| `staticmethod` | `@staticmethod` | `private-staticmethod`, `mangled-staticmethod` |
| `abstract-method` | `@abstractmethod` | `private-abstract-method`, `mangled-abstract-method` |
| `method-alias` | `__radd__ = __add__` referring to another method | `private-method-alias`, `mangled-method-alias` |
| `fixture` | `@pytest.fixture` or `@pytest_asyncio.fixture` |  |
| `test` | `test*`, as pytest and unittest find them |  |
| `override` | `@override` on a method | `private-override`, `mangled-override` |
| `deprecated` | `@deprecated(...)` of `warnings`, `typing_extensions` and the like | `private-deprecated`, `mangled-deprecated` |
| `sunder-method` | `_missing_`, `_generate_next_value_` of an Enum |  |
| `dunder-method` | `__x__` |  |

#### `method` -> `dunder-method`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `initialization` | `__new__`, `__init__`, `__post_init__` |  |
| `representation` | `__repr__`, `__str__`, `__format__`, `__bytes__` |  |
| `comparison` | `__eq__`, `__ne__`, `__lt__`, `__le__`, `__gt__`, `__ge__`, `__hash__` |  |
| `conversion` | `__bool__`, `__int__`, `__float__`, `__complex__`, `__index__`, `__round__`, `__trunc__`, `__floor__`, `__ceil__` |  |
| `operator` | `__add__`, `__sub__`, `__mul__`, ... with `__r*__` and `__i*__`, `__neg__`, ... |  |
| `container` | `__len__`, `__length_hint__`, `__iter__`, `__reversed__`, `__contains__`, `__getitem__`, `__setitem__`, `__delitem__`, `__missing__` |  |
| `context-manager` | `__enter__`, `__exit__`, `__aenter__`, `__aexit__` |  |
| `async-protocol` | `__aiter__`, `__anext__`, `__await__` |  |
| `attribute-access` | `__getattr__`, `__getattribute__`, `__setattr__`, `__delattr__`, `__dir__` |  |
| `descriptor` | `__get__`, `__set__`, `__delete__`, `__set_name__` |  |
| `pickling` | `__getstate__`, `__setstate__`, `__getnewargs__`, `__getnewargs_ex__`, `__reduce__`, `__reduce_ex__`, `__copy__`, `__deepcopy__` |  |

### `attribute`

Use `attribute` to keep declarations together. List a child group for a separate position.
[Compare the same declaration](../tutorial/order.md#attributes-and-fields) in a regular class
and a dataclass. Model fields and enum members keep their group even when their names are uppercase.

| Group | Matches | Name variants |
| --- | --- | --- |
| `attribute` | Class attributes, including ordinary `count = 0` and `age: int = 18` | `private-attribute`, `mangled-attribute` |
| `field` | Model fields, including dataclass parameters and recognized field factories | `private-field`, `mangled-field` |
| `enum-member` | Values declared in an enumeration | |
| `class-variable` | Explicit `ClassVar` and ordinary unannotated assignments in a dataclass | `private-class-variable`, `mangled-class-variable` |
| `constant` | Uppercase names or `Final` outside model fields, enum members and special names | `private-constant`, `mangled-constant` |
| `dunder-variable` | `__slots__`, `__match_args__`, `__hash__ = None` |  |

#### `attribute` -> `dunder-variable`

| Child group | Matches | Name variants |
| --- | --- | --- |
| `sunder-variable` | `_ignore_`, `_order_` of an Enum |  |

### `docstring` and `nested-class`

| Group | Matches | Name variants |
| --- | --- | --- |
| `docstring` | the docstring of the class |  |
| `nested-class` | a class inside, such as `Meta` or `Config` | `private-nested-class`, `mangled-nested-class` |

## When several groups match

The first matching custom group or `name:` entry wins. Otherwise ordnung selects the most specific
listed kind. For example, `property` beats `private-method` for `@property def _total`.
Within a kind, a listed name variant takes priority. If two kinds are equally specific, a name
variant wins the tie, followed by the entry that appears earlier in `order`.

For example, `@classmethod` and `@abstractmethod` on the same method match two equally specific
groups. With `["classmethod", "abstract-method"]`, the method goes to `classmethod`.
See [Private members](../tutorial/order.md#optional-fallbacks) for the fallback rules.
