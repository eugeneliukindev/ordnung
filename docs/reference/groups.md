# The built-in groups

ordnung tells the group of each member itself. A group with groups under it is their parent: a member goes to its
own group, or, when `group-order` does not list it, up to the nearest parent it lists; with none, to `*`.

How to read the lists:

- A group indented below another is its subgroup: `property` is below `method`.
- A name in bold is a group of its own kind. Below it, in plain type, stand its private groups: `private-property` for
  `_x` and `__x`, and in a class `mangled-property` for `__x` alone. A private group takes its members only when
  `group-order` lists it; otherwise they stay in their group. See [Private members](../guide/private.md).
- `mangled-<group>` is a part of `private-<group>`: leave it out, and `private-<group>` holds `__x` too.
- A module has no `mangled-<group>`: Python mangles `__x` inside a class only. In a module `__x` is a private name like
  `_x`.

## The groups of a module

```mermaid
flowchart LR
    module(("module"))
    module --> m_docstring["docstring"]
    module --> m_import["import"]
    module --> m_variable["variable"]
    module --> m_class["class"]
    module --> m_function["function"]
    module --> m_main["main-block"]
```

### `import`

- **`import`**: imports, and an `if` or a `try` of imports only
    - **`future-import`**: `from __future__ import ...`
    - **`type-checking`**: `if TYPE_CHECKING:`

### `variable`

- **`variable`**: the other assignments, such as `cache = {}`
    - `private-variable`: the private ones, `_x` and `__x`
    - **`dunder-variable`**: `__all__`, `__version__`, `__author__`
    - **`type-alias`**: `type X = ...`, `X: TypeAlias = ...`, `X = Union[...]` and the like
        - `private-type-alias`: the private ones, `_x` and `__x`
        - **`type-var`**: `TypeVar`, `ParamSpec`, `TypeVarTuple`
            - `private-type-var`: the private ones, `_x` and `__x`
        - **`new-type`**: `X = NewType("X", int)`
            - `private-new-type`: the private ones, `_x` and `__x`
    - **`constant`**: `UPPER_CASE` or `Final`
        - `private-constant`: the private ones, `_x` and `__x`
    - **`alias`**: `parse = _parse`: the name of another definition of the module
        - `private-alias`: the private ones, `_x` and `__x`
    - **`logger`**: `logging.getLogger(...)`, `structlog.get_logger(...)`
        - `private-logger`: the private ones, `_x` and `__x`
    - **`app`**: `FastAPI()`, `APIRouter()`, `Flask()`, `Blueprint()`, `Starlette()`, `Litestar()`, `Celery()`,
      `typer.Typer()` and the like
        - `private-app`: the private ones, `_x` and `__x`

### `class`

- **`class`**: the other classes
    - `private-class`: the private ones, `_x` and `__x`
    - **`protocol`**: a subclass of `Protocol`
        - `private-protocol`: the private ones, `_x` and `__x`
    - **`enum`**: a subclass of `Enum`, `IntEnum`, `StrEnum`, `Flag`, `IntFlag`
        - `private-enum`: the private ones, `_x` and `__x`
    - **`exception`**: a subclass of an exception, or of a class named `*Error`
        - `private-exception`: the private ones, `_x` and `__x`
    - **`typed-dict`**: a subclass of `TypedDict`, `X = TypedDict("X", {...})`
        - `private-typed-dict`: the private ones, `_x` and `__x`
    - **`named-tuple`**: a subclass of `NamedTuple`, `X = namedtuple("X", ...)`
        - `private-named-tuple`: the private ones, `_x` and `__x`
    - **`dataclass`**: `@dataclass`, `@attrs.define` and the like
        - `private-dataclass`: the private ones, `_x` and `__x`
    - **`abstract-class`**: a subclass of `ABC`, or of `metaclass=ABCMeta`
        - `private-abstract-class`: the private ones, `_x` and `__x`
    - **`metaclass`**: a subclass of `type`
        - `private-metaclass`: the private ones, `_x` and `__x`

### `function`

- **`function`**: functions, sync and async
    - `private-function`: the private ones, `_x` and `__x`
    - **`dunder-function`**: `__getattr__`, `__dir__` of a module (PEP 562)
    - **`fixture`**: `@pytest.fixture`
    - **`test`**: `test*`, as pytest finds them
    - **`endpoint`**: `@app.get(...)`, `@router.post(...)`, `@app.route(...)`, `@click.command()`, `@app.task`,
      `@hookimpl` and the like
        - `private-endpoint`: the private ones, `_x` and `__x`
    - **`deprecated`**: `@deprecated(...)` of `warnings`, `typing_extensions` and the like
        - `private-deprecated`: the private ones, `_x` and `__x`

### `docstring` and `main-block`

- **`docstring`**: the docstring of the module
- **`main-block`**: `if __name__ == "__main__":`

## The groups of a class

```mermaid
flowchart LR
    owner(("class"))
    owner --> c_docstring["docstring"]
    owner --> c_field["field"]
    owner --> c_variable["class-variable"]
    owner --> c_nested["nested-class"]
    owner --> c_method["method"]
```

### `method`

- **`method`**: the other methods
    - `private-method`: the private ones, `_x` and `__x`
        - `mangled-method`: of them, `__x` alone; listed, it takes them from `private-method`
    - **`property`**: `@property` with its setter and deleter, `@cached_property`
        - `private-property`: the private ones, `_x` and `__x`
            - `mangled-property`: of them, `__x` alone; listed, it takes them from `private-property`
    - **`classmethod`**: `@classmethod`
        - `private-classmethod`: the private ones, `_x` and `__x`
            - `mangled-classmethod`: of them, `__x` alone; listed, it takes them from `private-classmethod`
    - **`staticmethod`**: `@staticmethod`
        - `private-staticmethod`: the private ones, `_x` and `__x`
            - `mangled-staticmethod`: of them, `__x` alone; listed, it takes them from `private-staticmethod`
    - **`abstract-method`**: `@abstractmethod`
        - `private-abstract-method`: the private ones, `_x` and `__x`
            - `mangled-abstract-method`: of them, `__x` alone; listed, it takes them from `private-abstract-method`
    - **`method-alias`**: `__radd__ = __add__`: the name of a method of the class
        - `private-method-alias`: the private ones, `_x` and `__x`
            - `mangled-method-alias`: of them, `__x` alone; listed, it takes them from `private-method-alias`
    - **`fixture`**: `@pytest.fixture`
    - **`test`**: `test*`, as pytest and unittest find them
    - **`override`**: `@override`: what the class changes of a base
        - `private-override`: the private ones, `_x` and `__x`
            - `mangled-override`: of them, `__x` alone; listed, it takes them from `private-override`
    - **`deprecated`**: `@deprecated(...)` of `warnings`, `typing_extensions` and the like
        - `private-deprecated`: the private ones, `_x` and `__x`
            - `mangled-deprecated`: of them, `__x` alone; listed, it takes them from `private-deprecated`
    - **`sunder-method`**: `_missing_`, `_generate_next_value_` of an Enum
    - **`dunder-method`**: `__x__`
        - **`lifecycle`**: `__new__`, `__init__`, `__post_init__`, `__init_subclass__`, `__del__`, ...
        - **`representation`**: `__repr__`, `__str__`, `__format__`, `__bytes__`
        - **`comparison`**: `__eq__`, `__ne__`, `__lt__`, `__le__`, `__gt__`, `__ge__`, `__hash__`
        - **`conversion`**: `__bool__`, `__int__`, `__float__`, `__index__`, `__round__`, ...
        - **`operator`**: `__add__`, `__sub__`, `__mul__`, ... with `__r*__` and `__i*__`, `__neg__`, ...
        - **`container`**: `__len__`, `__iter__`, `__contains__`, `__getitem__`, `__setitem__`, ...
        - **`context-manager`**: `__enter__`, `__exit__`, `__aenter__`, `__aexit__`
        - **`async-protocol`**: `__aiter__`, `__anext__`, `__await__`
        - **`attribute-access`**: `__getattr__`, `__getattribute__`, `__setattr__`, `__delattr__`, `__dir__`
        - **`descriptor`**: `__get__`, `__set__`, `__delete__`, `__set_name__`
        - **`pickling`**: `__getstate__`, `__setstate__`, `__reduce__`, `__copy__`, `__deepcopy__`, ...

### `class-variable`

- **`class-variable`**: `ClassVar`, an assignment with no annotation in a plain class
    - `private-class-variable`: the private ones, `_x` and `__x`
        - `mangled-class-variable`: of them, `__x` alone; listed, it takes them from `private-class-variable`
    - **`constant`**: `UPPER_CASE` or `Final`
        - `private-constant`: the private ones, `_x` and `__x`
            - `mangled-constant`: of them, `__x` alone; listed, it takes them from `private-constant`
    - **`dunder-variable`**: `__slots__`, `__match_args__`, `__hash__ = None`
        - **`sunder-variable`**: `_ignore_`, `_order_` of an Enum

### `docstring`, `field` and `nested-class`

- **`docstring`**: the docstring of the class
- **`field`**: annotated fields; members of an Enum; fields of a dataclass, of pydantic, of Django
    - `private-field`: the private ones, `_x` and `__x`
        - `mangled-field`: of them, `__x` alone; listed, it takes them from `private-field`
- **`nested-class`**: a class inside, such as `Meta` or `Config`
    - `private-nested-class`: the private ones, `_x` and `__x`
        - `mangled-nested-class`: of them, `__x` alone; listed, it takes them from `private-nested-class`

A member may match two branches, as `@classmethod @abstractmethod def make` matches `classmethod` and
`abstract-method`: it goes to the deepest group `group-order` lists, and of two as deep, to the one earlier in
`group-order`.
