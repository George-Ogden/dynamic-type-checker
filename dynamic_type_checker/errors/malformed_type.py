import typing
from typing import Any

from ..utils import TypeAnnotation, quote_type, quote_value
from .base import DynamicTypeCheckingError
from .nested import _NestedError, _UnnestedError


class MalformedTypeError(_UnnestedError, DynamicTypeCheckingError): ...


class NestedMalformedTypeError(_NestedError[MalformedTypeError], MalformedTypeError):
    def __str__(self) -> str:
        if (
            isinstance(self.error, ExplicitlyDisallowedTypeError)
            and self.error.annotation is self.annotation
        ):
            return str(self.error)
        return f"{quote_type(self.annotation)} is not a valid type. {self.error}"


MalformedTypeError.nested_error = NestedMalformedTypeError


class MissingTypeArgumentsError(MalformedTypeError):
    def __str__(self) -> str:
        return f"{quote_type(self.annotation)} requires type arguments."


class InvalidLiteralValueError(MalformedTypeError):
    def __init__(self, value: Any) -> None:
        self.value = value

    def __str__(self) -> str:
        return f"{quote_type(typing.Literal)} types may only contain primitive values, enum values, nested literals or aliases to literal types (got {quote_value(self.value)}.)"


class ExplicitlyDisallowedTypeError(MalformedTypeError):
    def __init__(self, annotation: TypeAnnotation) -> None:
        super().__init__(annotation)

    def __str__(self) -> str:
        return f"{quote_type(self.annotation)} is not a valid type."
