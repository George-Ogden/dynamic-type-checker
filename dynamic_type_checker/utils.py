import types
import typing
from typing import Any, TypeGuard

from typing_extensions import TypeForm

type TypeAnnotation = (
    type | typing._SpecialForm | typing.TypeAliasType | types.UnionType | TypeForm | None
)


def is_in[T](item: Any, container: tuple[T, ...]) -> TypeGuard[T]:
    """Check whether an item is in a container using `is` instead of `==`."""
    return any(item is element for element in container)


def format_type(typ: TypeAnnotation, /) -> str:
    try:
        return typ.__name__  # mypy: ignore[union-attr]  # ty: ignore[missing-union-attribute]
    except AttributeError:
        return repr(typ)
