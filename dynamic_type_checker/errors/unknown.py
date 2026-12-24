from ..utils import TypeAnnotation, quote_type
from .base import DynamicTypeCheckingError


class UnknownTypeError(DynamicTypeCheckingError, NotImplementedError):
    def __init__(self, typ: TypeAnnotation) -> None:
        super().__init__(f"Unknown type {quote_type(typ)}.")
        self.typ = typ
