# Chapter 16 — Metaprogramming: Introspection, Descriptors, Metaclasses

## What you'll learn
- Introspection: `type`, `dir`, `getattr`, `vars`, `inspect`
- Type hints at runtime: `get_type_hints`, `Annotated` (how FastAPI and Pydantic read your code)
- Dynamic attribute access: `__getattr__`, `__getattribute__`, `__setattr__`
- **Descriptors**: how `@property`, methods, and ORM columns work
- `__init_subclass__` and class decorators: registries and plugins
- **Metaclasses**: what they are and when (rarely) to use them
- Dynamic class creation, `importlib` plugins
- Code generation and AST manipulation

Python's equivalent of Java annotations + reflection and Go's struct tags + `reflect`. You won't write this
every day, but it's how the libraries you use every day (FastAPI, Pydantic, SQLAlchemy, Django, pytest) work.

---

## 1. Introspection

```python
import inspect

class User:
    """A registered user."""
    role = "member"
    def __init__(self, name: str, age: int = 0):
        self.name, self.age = name, age
    def greet(self) -> str:
        return f"hi {self.name}"

u = User("Asha", 30)

print(type(u), type(u).__name__)           # <class '__main__.User'> User
print(isinstance(u, User))                 # True
print(vars(u))                             # {'name': 'Asha', 'age': 30}  ← instance __dict__
print([n for n in dir(u) if not n.startswith("_")])   # ['age', 'greet', 'name', 'role']
print(getattr(u, "name"), getattr(u, "email", "n/a")) # Asha n/a
setattr(u, "email", "a@x.com")
print(hasattr(u, "email"))                 # True
print(callable(u.greet))                   # True
print(User.__doc__, User.__mro__)

sig = inspect.signature(User.__init__)
for name, p in sig.parameters.items():
    print(name, p.annotation, p.default)
# self <class 'inspect._empty'> <class 'inspect._empty'>
# name <class 'str'> <class 'inspect._empty'>
# age <class 'int'> 0

print(inspect.getsource(User.greet))       # the function's source code
print(inspect.iscoroutinefunction(User.greet))   # False
```

`getattr(obj, name)` with a dynamic `name` is how frameworks call handler methods like `on_message` or `do_GET`.

---

## 2. Type hints at runtime: how FastAPI reads your function

```python
from typing import Annotated, get_type_hints, get_origin, get_args

class Query:                   # a "marker" object, like FastAPI's Query(...)
    def __init__(self, max_length: int):
        self.max_length = max_length

def search(q: Annotated[str, Query(max_length=50)], limit: int = 10) -> list[str]:
    ...

hints = get_type_hints(search, include_extras=True)
for name, hint in hints.items():
    if get_origin(hint) is Annotated:
        base, *meta = get_args(hint)
        print(name, base, [type(m).__name__ for m in meta])
    else:
        print(name, hint)
# q <class 'str'> ['Query']
# limit <class 'int'>
# return list[str]
```

A mini "framework" that validates and converts arguments from strings using the hints:

```python
import inspect

def call_with_query_params(fn, params: dict[str, str]):
    sig = inspect.signature(fn)
    hints = get_type_hints(fn, include_extras=True)
    kwargs = {}
    for name, p in sig.parameters.items():
        hint = hints.get(name, str)
        meta = []
        if get_origin(hint) is Annotated:
            hint, *meta = get_args(hint)
        if name in params:
            value = hint(params[name])                    # convert "10" → 10
            for m in meta:
                if isinstance(m, Query) and len(str(value)) > m.max_length:
                    raise ValueError(f"{name} too long")
            kwargs[name] = value
        elif p.default is inspect.Parameter.empty:
            raise ValueError(f"missing {name}")
    return fn(**kwargs)

def search(q: Annotated[str, Query(max_length=50)], limit: int = 10):
    return f"searching {q!r}, limit={limit} ({type(limit).__name__})"

print(call_with_query_params(search, {"q": "shoes", "limit": "5"}))
# searching 'shoes', limit=5 (int)
```

That's the core idea behind FastAPI's parameter parsing and Pydantic's validation (they do it far more
thoroughly, Pydantic's core is written in Rust).

---

## 3. Dynamic attributes

```python
class Config:
    def __init__(self, data: dict):
        self._data = data

    def __getattr__(self, name):            # called ONLY when normal lookup fails
        try:
            value = self._data[name]
        except KeyError:
            raise AttributeError(name) from None
        return Config(value) if isinstance(value, dict) else value

cfg = Config({"db": {"host": "localhost", "port": 5432}, "debug": True})
print(cfg.db.host, cfg.db.port, cfg.debug)   # localhost 5432 True
```

| Hook | When it runs |
|---|---|
| `__getattr__(self, name)` | attribute not found the normal way (safe to use) |
| `__getattribute__(self, name)` | **every** attribute access (easy to cause infinite recursion; rarely needed) |
| `__setattr__(self, name, value)` | every assignment `obj.x = ...` |
| `__delattr__` | `del obj.x` |

A read-only proxy that logs access:

```python
class Audited:
    def __init__(self, target):
        object.__setattr__(self, "_target", target)    # bypass our own __setattr__
    def __getattr__(self, name):
        print(f"read {name}")
        return getattr(self._target, name)
    def __setattr__(self, name, value):
        raise AttributeError("read-only")
```

---

## 4. Descriptors ⭐

A **descriptor** is an object, stored as a **class attribute**, that defines `__get__`, `__set__`, or
`__delete__`. When you access that attribute through an instance, Python calls those methods instead.

**Descriptors are how `@property`, methods (binding `self`), `@classmethod`, `@staticmethod`, `__slots__`, Django
model fields, and SQLAlchemy columns work.**

A reusable validated field:

```python
class Field:
    def __init__(self, type_, *, min_value=None):
        self.type = type_
        self.min_value = min_value

    def __set_name__(self, owner, name):         # called when the class is created: learn our attribute name
        self.name = name
        self.private = "_" + name

    def __get__(self, obj, objtype=None):
        if obj is None:                           # accessed on the class itself: return the descriptor
            return self
        return getattr(obj, self.private)

    def __set__(self, obj, value):
        if not isinstance(value, self.type):
            raise TypeError(f"{self.name} must be {self.type.__name__}")
        if self.min_value is not None and value < self.min_value:
            raise ValueError(f"{self.name} must be >= {self.min_value}")
        setattr(obj, self.private, value)


class Product:
    price = Field(int, min_value=0)
    name = Field(str)

    def __init__(self, name, price):
        self.name = name          # goes through Field.__set__
        self.price = price

p = Product("book", 499)
print(p.price)                    # 499
p.price = -1                      # ValueError: price must be >= 0
```

### Attribute lookup order (for `obj.x`)

1. **Data descriptor** on the class (defines `__set__` or `__delete__`, e.g. `property`, `Field`) wins.
2. Otherwise the instance's `__dict__`.
3. Otherwise a **non-data descriptor** on the class (only `__get__`, e.g. functions → bound methods) or a plain class attribute.
4. Otherwise `__getattr__`.

Functions are non-data descriptors: `obj.method` calls `function.__get__(obj, type)`, which returns a
**bound method** with `self` filled in. That's where `self` comes from.

`functools.cached_property` is a non-data descriptor: first access computes and stores the value in the
instance `__dict__`, so later accesses skip the descriptor entirely.

---

## 5. `__init_subclass__`: hooks when a class is subclassed

The simplest way to build **registries and plugin systems** without metaclasses.

```python
class EventHandler:
    registry: dict[str, type["EventHandler"]] = {}

    def __init_subclass__(cls, event: str, **kwargs):
        super().__init_subclass__(**kwargs)
        EventHandler.registry[event] = cls

    def handle(self, payload: dict) -> str:
        raise NotImplementedError


class OrderCreated(EventHandler, event="order.created"):
    def handle(self, payload):
        return f"reserve stock for order {payload['id']}"

class PaymentFailed(EventHandler, event="payment.failed"):
    def handle(self, payload):
        return f"notify user {payload['user']}"


def dispatch(event: str, payload: dict) -> str:
    return EventHandler.registry[event]().handle(payload)

print(dispatch("order.created", {"id": 7}))    # reserve stock for order 7
print(list(EventHandler.registry))             # ['order.created', 'payment.failed']
```

### Class decorators

```python
ROUTES: dict[str, type] = {}

def route(path: str):
    def register(cls):
        ROUTES[path] = cls
        return cls
    return register

@route("/users")
class UserResource: ...
```

---

## 6. Metaclasses

Classes are objects too. Their type is a **metaclass**. By default, it's `type`.

```python
class A: pass
print(type(A))             # <class 'type'>
print(type(type))          # <class 'type'>
```

`type` can create classes dynamically:

```python
def greet(self): return f"hi from {type(self).__name__}"
Dog = type("Dog", (object,), {"sound": "woof", "greet": greet})
print(Dog().greet(), Dog.sound)     # hi from Dog woof
```

A custom metaclass customizes **class creation**:

```python
class ModelMeta(type):
    def __new__(mcls, name, bases, namespace):
        fields = {k: v for k, v in namespace.items() if isinstance(v, Field)}
        cls = super().__new__(mcls, name, bases, namespace)
        cls._fields = list(fields)
        cls._table = namespace.get("__table__", name.lower() + "s")
        return cls

class Model(metaclass=ModelMeta):
    def insert_sql(self) -> str:
        cols = ", ".join(self._fields)
        marks = ", ".join("?" for _ in self._fields)
        return f"INSERT INTO {self._table} ({cols}) VALUES ({marks})"

class Customer(Model):
    name = Field(str)
    age = Field(int, min_value=0)

print(Customer._fields, Customer._table)       # ['name', 'age'] customers
print(Customer().insert_sql())                 # INSERT INTO customers (name, age) VALUES (?, ?)
```

That's the essence of how Django models and older ORMs collect field definitions.

> "Metaclasses are deeper magic than 99% of users should ever worry about." — Tim Peters

Prefer, in order: plain functions → decorators → `__init_subclass__` / `__set_name__` → metaclasses.
Metaclasses also conflict when combining classes with different metaclasses.

---

## 7. Dynamic imports and plugins

```python
import importlib
import pkgutil

def load_plugins(package_name: str) -> list:
    package = importlib.import_module(package_name)
    modules = []
    for info in pkgutil.iter_modules(package.__path__):
        modules.append(importlib.import_module(f"{package_name}.{info.name}"))
    return modules

# load_plugins("myapp.handlers")  → importing each module triggers __init_subclass__ registration

handler_cls = getattr(importlib.import_module("json"), "JSONDecoder")   # load a class by dotted path
```

Installed-package plugins use **entry points** (`importlib.metadata.entry_points(group="myapp.plugins")`),
which is how pytest plugins are discovered.

⚠️ Never import modules or call `getattr` with names coming from user input.

---

## 8. Code generation and the AST

### Generating code from schemas

Real projects generate code instead of writing it by hand:
- `datamodel-code-generator`: OpenAPI / JSON Schema → Pydantic models.
- `grpcio-tools`: `.proto` → Python messages and stubs (Chapter 13).
- `openapi-python-client`: OpenAPI → typed HTTP client.
- Alembic `--autogenerate`: models → migration scripts.

### Working with the AST

```python
import ast

source = "total = price * qty + tax"
tree = ast.parse(source)
print(ast.dump(tree.body[0].value, indent=2))

class FindNames(ast.NodeVisitor):
    def __init__(self): self.names = set()
    def visit_Name(self, node):
        self.names.add(node.id)

v = FindNames()
v.visit(tree)
print(v.names)          # {'total', 'price', 'qty', 'tax'}
```

A **safe calculator** that evaluates arithmetic without `eval`:

```python
import ast
import operator as op

OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.USub: op.neg}

def safe_eval(expr: str) -> float:
    def ev(node):
        match node:
            case ast.Constant(value=int() | float() as v):
                return v
            case ast.BinOp(left, operator, right) if type(operator) in OPS:
                return OPS[type(operator)](ev(left), ev(right))
            case ast.UnaryOp(operator, operand) if type(operator) in OPS:
                return OPS[type(operator)](ev(operand))
            case _:
                raise ValueError("unsupported expression")
    return ev(ast.parse(expr, mode="eval").body)

print(safe_eval("2 * (3 + 4) - -1"))    # 15
safe_eval("__import__('os').system('ls')")   # ValueError
```

Linters (ruff, pylint), formatters, pytest's assertion rewriting, and type checkers are all AST tools.

---

## Common mistakes

- Using metaclasses where a decorator or `__init_subclass__` would do.
- Infinite recursion in `__getattribute__` / `__setattr__` (use `object.__getattribute__(self, name)`).
- `getattr`/`importlib` with user-controlled names.
- Forgetting `if obj is None: return self` in a descriptor's `__get__`.
- Reading `__annotations__` directly instead of `typing.get_type_hints` (breaks with string annotations).

---

## Practice

1. Write a `@validate_types` decorator that checks argument types against the function's type hints at call time.
2. Write a `Positive` descriptor and a `NonEmptyString` descriptor; use them in a `Product` class.
3. Build a command registry with `__init_subclass__` for a CLI: `class Deploy(Command, name="deploy")`; dispatch from `sys.argv`.
4. Write a mini-ORM: a `Model` base (metaclass or `__init_subclass__`) that collects `Field`s and generates `CREATE TABLE` and `INSERT` SQL for SQLite.
5. Extend `safe_eval` to support variables passed in a dict and the `**` operator with a limit on exponent size.

<details>
<summary>Solution (1)</summary>

```python
import functools
import inspect
from typing import get_type_hints

def validate_types(fn):
    hints = get_type_hints(fn)
    sig = inspect.signature(fn)

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        bound = sig.bind(*args, **kwargs)
        for name, value in bound.arguments.items():
            expected = hints.get(name)
            if isinstance(expected, type) and not isinstance(value, expected):
                raise TypeError(f"{name} must be {expected.__name__}, got {type(value).__name__}")
        return fn(*args, **kwargs)
    return wrapper

@validate_types
def create_user(name: str, age: int) -> dict:
    return {"name": name, "age": age}

print(create_user("Asha", 30))
create_user("Asha", "30")     # TypeError: age must be int, got str
```
</details>

---

## Interview check
- What is a descriptor? How does `@property` work under the hood?
- Where does `self` come from when you call `obj.method()`?
- `__getattr__` vs `__getattribute__`?
- What is a metaclass? Give a real use. What would you use instead?
- How does FastAPI know which parameters are path, query, or body parameters?
- How would you build a plugin system in Python?
- Why is `eval` dangerous, and how can `ast` help?

<details>
<summary>Answers</summary>

**What is a descriptor? How does `@property` work under the hood?**
An object stored as a class attribute that defines `__get__` / `__set__` / `__delete__`; attribute access on instances is routed through those methods. `property` is a data descriptor whose `__get__` calls your getter and whose `__set__` calls your setter (or raises if there isn't one).

**Where does `self` come from when you call `obj.method()`?**
Functions are descriptors. `obj.method` finds the function on the class and calls its `__get__(obj, type)`, which returns a **bound method** that stores `obj` and passes it as the first argument when called.

**`__getattr__` vs `__getattribute__`?**
`__getattribute__` runs on **every** attribute access (easy to recurse infinitely; use `object.__getattribute__`). `__getattr__` runs only when normal lookup fails — the safe hook for proxies and lazy or dynamic attributes.

**What is a metaclass? Give a real use. What would you use instead?**
The class of a class: it controls how classes are created (`type` is the default). Real uses: ORMs collecting field definitions (Django models, older SQLAlchemy), ABCMeta, enums. Prefer simpler tools first: class decorators, `__init_subclass__`, `__set_name__`, descriptors.

**How does FastAPI know which parameters are path, query, or body parameters?**
It inspects the function signature (`inspect.signature`) and type hints at startup: names that appear in the path template are path parameters, simple types are query parameters, and Pydantic models are the body. `Path()`, `Query()`, `Body()` and `Depends()` defaults override that.

**How would you build a plugin system in Python?**
A registry populated by `__init_subclass__` or a decorator, plus discovery: import modules from a package with `pkgutil.iter_modules` + `importlib.import_module`, or load installed plugins via entry points (`importlib.metadata.entry_points(group="myapp.plugins")`). Validate plugins against a Protocol.

**Why is `eval` dangerous, and how can `ast` help?**
`eval` runs arbitrary code — `__import__('os').system(...)` — and "restricted globals" are easy to escape. With `ast.parse(expr, mode="eval")` you can walk the tree and evaluate only whitelisted node types (numbers, + − × ÷), rejecting names, calls and attributes. For literals, `ast.literal_eval` is safe.

</details>
