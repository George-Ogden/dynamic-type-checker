from ..utils import TypeAnnotation, quote, quote_value
from ..wrapped_types.wrapped import WrappedType
from .base import DynamicTypeCheckingError


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: WrappedType, obj: object) -> None:
        self.wrapped_type = typ
        self.obj = obj

    @property
    def typ(self) -> TypeAnnotation:
        return self.wrapped_type.python_type

    def __str__(self) -> str:
        return f"{quote_value(self.obj)} is not an instance of {quote(self.wrapped_type)}."
