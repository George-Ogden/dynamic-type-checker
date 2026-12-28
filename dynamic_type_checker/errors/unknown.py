from ..utils import quote_type
from .base import DynamicTypeCheckingError
from .nested import _NestedError, _UnnestedError


class UnknownTypeError(_UnnestedError, NotImplementedError, DynamicTypeCheckingError):
    def __str__(self) -> str:
        return f"Unknown type {quote_type(self.annotation)}."


class NestedUnknownTypeError(_NestedError[UnknownTypeError], UnknownTypeError):
    def __str__(self) -> str:
        if self.error.annotation is self.annotation:
            return str(self.error)
        return f"{UnknownTypeError.__str__(self)} {self.error}"


UnknownTypeError.nested_error = NestedUnknownTypeError
