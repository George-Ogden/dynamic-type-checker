from inspect import formatannotation
import types
import typing
from typing import Any, TypeGuard

from typing_extensions import TypeForm, sentinel

type TypeAnnotation = (
    type | typing._SpecialForm | typing.TypeAliasType | types.UnionType | TypeForm | None
)


def is_in[T](item: Any, container: tuple[T, ...]) -> TypeGuard[T]:
    """Check whether an item is in a container using `is` instead of `==`."""
    return any(item is element for element in container)


def quote(item: object, /) -> str:
    return f"`{item}`"


def format_type(typ: TypeAnnotation, /) -> str:
    return formatannotation(typ)


def quote_type(typ: TypeAnnotation, /) -> str:
    return quote(format_type(typ))


def format_value(value: object, /) -> str:
    return repr(value)


def quote_value(value: object, /) -> str:
    return quote(format_value(value))


_Missing = sentinel("_Missing")
