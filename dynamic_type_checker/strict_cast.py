from typing import Any, overload

from typing_extensions import TypeForm

from .check_type import check_type
from .errors import StrictCastError


@overload
def strict_cast[T](typ: TypeForm[T], obj: object, /) -> T: ...


@overload
def strict_cast(typ: Any, obj: object, /) -> Any: ...


def strict_cast(typ: Any, obj: object, /) -> Any:
    """
    Raises a `StrictCastError` if `obj` is not of `type` `T`.
    Otherwise, return `obj`.
    If there is an issue with `typ`, a `MalformedTypeError` is raised.
    If the type is not supported, a `NotImplementedError` is raised.
    """
    if check_type(typ, obj):
        return obj
    raise StrictCastError(typ, obj)
