from __future__ import annotations

from typing import TYPE_CHECKING

from ..utils import TypeAnnotation, quote, quote_value
from .base import DynamicTypeCheckingError

if TYPE_CHECKING:
    from ..wrapped_types import WrappedType


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: WrappedType, obj: object) -> None:
        self.wrapped_type = typ
        self.obj = obj

    @property
    def typ(self) -> TypeAnnotation:
        return self.wrapped_type.python_type

    def __str__(self) -> str:
        return f"{quote_value(self.obj)} is not an instance of {quote(self.wrapped_type)}."
