from typing import Any, overload

from typing_extensions import TypeForm

from .check_type import check_type
from .errors import DynamicTypeCheckingError


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: TypeForm, obj: object) -> None:
        self.typ = typ
        self.obj = obj

    def __str__(self) -> str:
        try:
            type_name = self.typ.__name__  # ty: ignore[missing-attribute]
        except AttributeError:
            type_name = repr(self.typ)
        return f"{self.obj!r} is not an instance of {type_name!r}."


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
