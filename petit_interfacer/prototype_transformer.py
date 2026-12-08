import asyncio
import functools
import inspect
from typing import (Any, Callable, Dict, Final, List, Optional, Set, TypeVar,
                    Union, get_args, get_origin, get_type_hints)

from .exceptions import MissingHints
from .utils import (clean_union_type, is_already_described_prototype,
                    is_proxy_class, is_real_optional, validate_blindbind, get_parameters_hint)

NoneType = type(None)
T = TypeVar('T')
U = TypeVar('U')

base_code: Final[str] = "lambda {all_params}: func({reduced_params})"

async_string = """
async def {func_name}({all_params}):
    return await func({reduced_params})
output = {func_name}
"""


def adapt_for(all_args: List[str], proto: Callable[[T], U], args: Dict[str, str], is_async: bool) -> Callable[[Callable], Callable]:
    """Build a decorator that wraps a function into the signature of `proto`.

    `all_args` are the parameter names of `proto` and `args` maps each
    prototype parameter name to the name of the function parameter it feeds.
    The wrapper is generated with `eval` (sync) or `exec` (async).

    Raises:
        TypeError: if the function and the prototype are not both sync or both async.
    """
    def decorator(func: Callable):
        if is_already_described_prototype(func, proto):
            # the function already matches the prototype, no adapter needed
            return func
        # TODO: bind remaining params if `func` has more default params than all_args
        new_func = None
        if asyncio.iscoroutinefunction(func):
            if not is_async:
                raise TypeError(
                    'Expected sync function and got async function'
                )
            context = {'output': None, 'func': func}
            string = async_string.format(
                func_name=func.__name__,
                all_params=','.join(all_args),
                reduced_params=','.join(
                    f'{new_name}={old_name}' for old_name, new_name in args.items())
            )
            exec(string, context)
            new_func = context['output']
        else:
            if is_async:
                raise TypeError(
                    'Expected async function and got sync function')
            string = base_code.format(
                all_params=','.join(all_args),
                reduced_params=','.join(
                    f'{new_name}={old_name}' for old_name, new_name in args.items())
            )
            new_func: Callable = eval(
                string,
                {'func': func},
            )
        return functools.wraps(func)(new_func)
    return decorator


# TODO: not enough type hint
def make_transfomer(all_args: List[str], proto: Callable[[T], U]) -> Callable[[Callable], Callable]:
    """Partially apply `adapt_for` with the prototype and its parameter names."""
    return functools.partial(adapt_for, all_args, proto)


# TODO: type hint seems false
def transformer_from_prototype(proto: Callable[[T], U]):
    """Return a transformer for `proto`.

    The result must be called with `(args, is_async)`, where `args` maps each
    prototype parameter name to a function parameter name, and returns a
    decorator. `interface_binder_for` computes `args` from the type hints.
    """
    return make_transfomer(inspect.signature(proto).parameters.keys(), proto)


def interface_binder_for(proto: T) -> Callable[[Callable], T]:
    """Return a decorator that binds functions to the signature of `proto`.

    Each parameter of the decorated function is matched with a parameter of
    `proto` using type hints (`issubclass`, or `ClassProxyTest.is_correct_type`).
    The decorated function then accepts the full prototype and only receives the
    arguments it asked for.

    Special annotations:

    - `RealOptional[T]`: the decorated function doesn't have to ask for this
      parameter. Every other prototype parameter is required.
    - `BlindBind[T]`: receives the decorated function's unannotated parameter.
      A prototype can have at most one `BlindBind` parameter. Without one, an
      unannotated parameter receives `None`.

    If `proto` is a coroutine function, decorated functions must be coroutine
    functions too, and vice versa.

    Raises:
        TooManyBlindBinds: if `proto` has more than one `BlindBind` parameter.
        MissingHints: (from the decorator) if a required parameter can't be bound.
        TypeError: (from the decorator) if the function is sync and `proto` is
            async, or the opposite.
    """
    parameters = get_parameters_hint(proto)
    required_names: Set[str] = {
        name for name, value in parameters.items() if not is_real_optional(value)
    }
    names = [name for name in parameters.keys()]
    classes = [cls for cls in parameters.values()]
    is_async = asyncio.iscoroutinefunction(proto)
    # check if only one BlindBind
    blind_param = validate_blindbind(names, classes)
    transformer = transformer_from_prototype(proto)

    def f(func: Callable):
        res: Dict[str, str] = {}
        sig = get_parameters_hint(func)

        # unannotated parameters are missing from the type hints, add them as None
        for n, v in inspect.signature(func).parameters.items():
            if n not in sig:
                sig[n] = None
        handled_params = 0
        for param_name, annotation in sig.items():
            if inspect.isclass(annotation):
                for i, cls in enumerate(classes):
                    if get_origin(cls) is Union:
                        cls = list(get_args(cls))
                        clean_union_type(cls)
                    # kinda ugly, but this is compile time
                    a = cls
                    if not isinstance(cls, list):
                        a = [cls]
                    for c in a:
                        if is_proxy_class(c):
                            # c: ClassProxyTest
                            if c.is_correct_type(annotation):
                                res[names[i]] = param_name
                                handled_params += 1
                                break
                        elif issubclass(annotation, c):
                            res[names[i]] = param_name
                            handled_params += 1
                            break

            elif annotation is None:
                res[blind_param] = param_name
        keys = set(res.keys())

        if len(sig) == handled_params + 1:
            for key in sig.keys():
                if key not in keys:
                    res[blind_param] = key

        # validate required names
        for name in required_names:
            if name not in res:
                raise MissingHints(
                    f"Wasn't able to bind all parameters based on annotations for function: {func.__name__}"
                    f"| failed to bind {name}"
                )

        return transformer(res, is_async)(func)
    return f
