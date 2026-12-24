from ..utils import TypeAnnotation, quote_type, quote_value
from .base import DynamicTypeCheckingError


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: TypeAnnotation, obj: object) -> None:
        self.typ = typ
        self.obj = obj

    def __str__(self) -> str:
        return f"{quote_value(self.obj)} is not an instance of {quote_type(self.typ)}."
