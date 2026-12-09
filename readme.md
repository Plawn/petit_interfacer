# petit_interfacer

![Codecov](https://img.shields.io/codecov/c/gh/Plawn/petit_interfacer)
[![GitHub license](https://img.shields.io/github/license/Plawn/petit_interfacer)](https://github.com/Plawn/petit_interfacer/blob/main/LICENSE.TXT)

Bind user functions to a fixed prototype using their type hints.

## What is it for?

Your framework calls handlers with a fixed set of arguments, but you don't want
to force every handler to declare that exact signature.

`petit_interfacer` reads the type hints of the handler and builds, once, at
decoration time, a small adapter that takes the full prototype and forwards only
the arguments the handler asked for. No `**kwargs` is involved at call time: the
generated wrapper has an explicit signature.

## Installation

```bash
pip install petit_interfacer
```

Python 3.8 or later is required.

## Quick start

```python
from typing import Any, Optional

from petit_interfacer import BlindBind, RealOptional, interface_binder_for


class Worker: ...
class Session: ...
class Body: ...


# The prototype your framework calls
def proto(
    worker: RealOptional[Worker],
    session: RealOptional[Session],
    body: BlindBind[RealOptional[Body]],
) -> Optional[Any]:
    ...


bind_interface = interface_binder_for(proto)


@bind_interface
def handler1(w: Worker) -> Any:
    # bound by type: `w` receives `worker`
    return w


@bind_interface
def handler2(w: Worker, payload) -> Any:
    # `payload` has no annotation, so it is bound to the BlindBind parameter (`body`)
    return payload


@bind_interface
def handler3(body) -> Any:
    # a single unannotated parameter is bound to the BlindBind parameter
    return body


worker, session, body = Worker(), Session(), Body()

# Every handler is now called with the full prototype
assert handler1(worker=worker, session=session, body=body) is worker
assert handler2(worker=worker, session=session, body=body) is body
assert handler3(worker=worker, session=session, body=body) is body
```

## How binding works

When a function is decorated, each of its parameters is matched against the
prototype:

1. **By type.** If the parameter is annotated with a class, it is bound to the
   prototype parameter whose type it is a subclass of (`issubclass`), or whose
   `ClassProxyTest` accepts it (see below).
2. **Unannotated parameter.** A parameter without annotation is bound to the
   prototype's `BlindBind` parameter.
3. **Required parameters.** Every prototype parameter that is not wrapped in
   `RealOptional` must have been bound, otherwise `MissingHints` is raised.

If the function's parameters already accept the prototype's types, position by
position (each prototype type is a subclass of the function's type at the same
position), the function is returned unchanged, without an adapter.

Binding is decided only once, when the function is decorated. A function that
can't be bound fails at import time, not when it is called.

## Annotations

| Annotation | Meaning |
|---|---|
| `RealOptional[T]` | The decorated function doesn't have to ask for this parameter. Parameters without `RealOptional` are required. |
| `BlindBind[T]` | Receives the decorated function's unannotated parameter. A prototype can have at most one `BlindBind`, otherwise `TooManyBlindBinds` is raised. |
| `Dataclass` | Matches any dataclass (see below). |

They can be nested, for example `BlindBind[RealOptional[Body]]`.

## Basic types

Binding relies on types, so two parameters of the same built-in type (two
`int`, two `str`) can't be told apart. Subclass the built-in type to give each
parameter its own type:

```python
from typing import Any

from petit_interfacer import RealOptional, interface_binder_for


class Port(int): ...
class Address(str): ...


def proto(port: Port, address: RealOptional[Address]) -> Any:
    ...


@interface_binder_for(proto)
def serve(p: Port) -> int:
    return p


assert serve(port=Port(8080), address=Address('localhost')) == 8080
```

## Dataclasses and custom checks: `ClassProxyTest`

Dataclasses can't be detected with `issubclass`. For this kind of type, the lib
provides `ClassProxyTest`: subclass it and implement `is_correct_type`, which is
called with the annotation of the decorated function's parameter.

`Dataclass` is provided out of the box. It is equivalent to:

```python
from dataclasses import is_dataclass
from typing import Any

from petit_interfacer import ClassProxyTest


class Dataclass(ClassProxyTest):
    """Matches any dataclass."""
    @staticmethod
    def is_correct_type(t: Any) -> bool:
        return is_dataclass(t)
```

Usage:

```python
from dataclasses import dataclass
from typing import Any

from petit_interfacer import Dataclass, RealOptional, interface_binder_for


@dataclass
class User:
    name: str


def proto(data: RealOptional[Dataclass]) -> Any:
    ...


@interface_binder_for(proto)
def greet(user: User) -> str:
    return f'Hello {user.name}'


assert greet(data=User('Ada')) == 'Hello Ada'
```

## Async functions

If the prototype is a coroutine function, the decorated functions must be
coroutine functions too, and vice versa. Otherwise a `TypeError` is raised at
decoration time.

```python
import asyncio
from typing import Any

from petit_interfacer import RealOptional, interface_binder_for


class Port(int): ...
class Address(str): ...


async def proto(port: Port, address: RealOptional[Address]) -> Any:
    ...


@interface_binder_for(proto)
async def handler(p: Port) -> int:
    await asyncio.sleep(0)
    return p


assert asyncio.run(handler(Port(78), Address(''))) == 78
```

## Errors

All exceptions live in `petit_interfacer.exceptions`.

| Exception | Raised when |
|---|---|
| `MissingHints` | A required (non-`RealOptional`) prototype parameter couldn't be bound. |
| `TooManyBlindBinds` | The prototype has more than one `BlindBind` parameter. |
| `TypeError` | The prototype is async and the function is sync, or the opposite. |

## Limitations

- When a function has several unannotated parameters, all of them target the
  same `BlindBind` parameter and only the last one is bound. The others are left
  unbound, so the wrapper fails when it is called. Annotate all parameters but
  one.
- A parameter annotated with a type that matches nothing in the prototype is
  not reliably bound to `BlindBind`: depending on parameter order, decoration
  can fail. Leave the `BlindBind` parameter unannotated.
- If the prototype has no `BlindBind` parameter, an unannotated parameter is
  not rejected: it silently receives `None`.
- The "already matches" shortcut only compares annotated parameters, and
  ignores extra parameters of the function. A prototype without any type hints
  therefore returns every function unchanged.
- The adapter is generated with `eval` / `exec` at decoration time.
- `Remove` is exported but not implemented yet.

## Running the tests

```bash
./test.sh        # flake8 syntax checks, tests with coverage, HTML report
python test.py   # tests only
```
