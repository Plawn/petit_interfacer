from __future__ import annotations

from abc import ABC, abstractstaticmethod
from dataclasses import is_dataclass
from typing import Any, Callable, List, Optional, TypeVar, Union, get_args, get_origin, get_type_hints, Dict

from .exceptions import TooManyBlindBinds

T = TypeVar('T')
U = TypeVar('U')

def get_parameters_hint(func: Callable) -> Dict[str, Any]:
    """Return the resolved type hints of `func`'s parameters, without the return type."""
    parameters = get_type_hints(func)
    if 'return' in parameters:
        del parameters['return']
    return parameters

class ClassProxyTest(ABC):
    """Base class for types that can't be matched with `issubclass`.

    Subclass it and implement `is_correct_type`, which receives the annotation
    of the decorated function's parameter. It was originally written to
    support dataclasses (see `Dataclass`).
    """
    @abstractstaticmethod
    def is_correct_type(t: Any) -> bool: ...


def is_proxy_class(cls: Any) -> bool:
    return issubclass(cls, ClassProxyTest)


class _RealOptional:
    ...


def is_real_optional(t: Any) -> bool:
    return get_origin(t) is Union and _RealOptional in get_args(t)


class _BlindBind:
    ...

class _Remove:
    ...


def is_blindbind(t: Any) -> bool:
    return get_origin(t) is Union and _BlindBind in get_args(t)


def clean_union_type(l: list) -> None:
    if _BlindBind in l:
        l.remove(_BlindBind)
    if _RealOptional in l:
        l.remove(_RealOptional)


# The decorated function doesn't have to ask for this parameter
RealOptional = Union[T, _RealOptional]
# Receives the decorated function's unannotated parameter (one per prototype)
BlindBind = Union[T, _BlindBind]
# Not implemented yet
Remove = Union[T, _Remove]


class Dataclass(ClassProxyTest):
    """Match any dataclass, as dataclasses can't be detected with `issubclass`."""
    def is_correct_type(t: Any) -> bool:
        return is_dataclass(t)


def validate_blindbind(names: List[str], classes: List[Any]) -> Optional[str]:
    """Return the name of the prototype's `BlindBind` parameter, or None.

    Raises:
        TooManyBlindBinds: if there is more than one `BlindBind` parameter.
    """
    blind_param: Optional[str] = None
    for name, v in zip(names, classes):
        if is_blindbind(v):
            if blind_param is None:
                blind_param = name
            else:
                raise TooManyBlindBinds(
                    'Invalid prototype, you can only have one BlindBind'
                )
    return blind_param


def is_already_described_prototype(func: Callable, proto: Callable) -> bool:
    """Return True if `func` can already be called with `proto`'s types.

    Each annotated parameter type of `proto` must be a subclass of the type at
    the same position in `func`. Unannotated parameters are ignored, and so are
    extra parameters of `func`.
    """
    func_proto = get_parameters_hint(func)
    l = list(func_proto.values())
    described_proto = get_parameters_hint(proto)


    for i, value in enumerate(described_proto.values()):
        try:
            if not issubclass(value, l[i]):
                return False
        except Exception:
            return False
    return True