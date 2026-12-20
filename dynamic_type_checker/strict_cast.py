from typing import Any, overload

from typing_extensions import TypeForm

from .check_type import check_type
from .errors import DynamicTypeCheckingError
from .utils import format_type


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: TypeForm, obj: object) -> None:
        self.typ = typ
        self.obj = obj

    def __str__(self) -> str:
        return f"`{self.obj}` is not an instance of `{format_type(self.typ)}`."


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
