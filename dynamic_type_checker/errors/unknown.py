from ..utils import TypeAnnotation
from .base import DynamicTypeCheckingError


class UnknownTypeError(DynamicTypeCheckingError, NotImplementedError):
    def __init__(self, typ: TypeAnnotation, obj: object = None) -> None:
        super().__init__(f"Unable to type check {obj!r} due to unknown type {typ!r}.")
        self.obj = obj
        self.typ = typ
