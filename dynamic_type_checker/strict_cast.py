from typing import Any, overload

from typing_extensions import TypeForm

from .errors import StrictCastError
from .wrapped_types import WrappedType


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
    wrapped_typ = WrappedType.validate(typ)
    if wrapped_typ.check(obj):
        return obj
    raise StrictCastError(wrapped_typ, obj)
