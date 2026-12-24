from ..utils import TypeAnnotation, format_type
from .base import DynamicTypeCheckingError


class StrictCastError(DynamicTypeCheckingError):
    def __init__(self, typ: TypeAnnotation, obj: object) -> None:
        self.typ = typ
        self.obj = obj

    def __str__(self) -> str:
        return f"`{self.obj}` is not an instance of `{format_type(self.typ)}`."
