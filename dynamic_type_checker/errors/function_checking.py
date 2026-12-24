from collections.abc import Iterable
import inspect
import types
from typing import Self

import attrs

from ..utils import TypeAnnotation, format_value, quote, quote_type, quote_value
from .base import DynamicTypeCheckingError


@attrs.frozen(repr=True, slots=True)
class FunctionWithSignature:
    function: types.FunctionType
    signature: inspect.Signature

    @classmethod
    def from_function(cls, function: types.FunctionType, /) -> Self:
        return cls(function, inspect.signature(function))


@attrs.frozen(repr=True, slots=True)
class InvalidArgument:
    parameter: inspect.Parameter
    argument: object

    def __str__(self) -> str:
        if self.parameter.kind is inspect.Parameter.VAR_KEYWORD:
            assert isinstance(self.argument, dict)
            formatted_argument = (
                f"({str.join(', ', (f'{k}={format_value(v)}' for k, v in self.argument.items()))})"
            )
        else:
            formatted_argument = format_value(self.argument)
        return f"Parameter {quote(self.parameter)} received {quote(formatted_argument)}"


@attrs.frozen(repr=True, slots=True)
class InvalidDefaultArgument:
    parameter: inspect.Parameter
    default_value: object

    def __str__(self) -> str:
        return f"Parameter {quote(self.parameter.replace(default=inspect._empty))} has default {quote_value(self.default_value)}"


@attrs.frozen(repr=True, slots=True)
class InvalidReturnValue:
    annotation: TypeAnnotation
    return_value: object

    def __str__(self) -> str:
        return f"Return expected {quote_type(self.annotation)}, received {quote_value(self.return_value)}"


class FunctionTypeCheckingError(DynamicTypeCheckingError):
    def __init__(
        self, function_with_signature: FunctionWithSignature, /, *, extra_msg: str = ""
    ) -> None:
        self.function = function_with_signature.function
        self.signature = function_with_signature.signature

    @property
    def function_name(self) -> str:
        return self.function.__name__

    @property
    def signature_info(self) -> str:
        return f"Signature is `{self.function_name}{self.signature}`"

    def error_components(self) -> tuple[str, ...]:
        return (self.signature_info,)

    def __str__(self) -> str:
        return str.join("\n", self.error_components())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionTypeCheckingError):
            return self.function == other.function
        return NotImplemented


class FunctionBindingError(FunctionTypeCheckingError):
    def __init__(self, function: FunctionWithSignature, type_error: TypeError) -> None:
        super().__init__(function)
        self.extra_error = type_error

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error binding arguments to {self.function_name!r}",
            str(self.extra_error),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionBindingError):
            return super().__eq__(other) and self.extra_error == other.extra_error
        return NotImplemented


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(
        self, function: FunctionWithSignature, arguments: Iterable[InvalidArgument]
    ) -> None:
        super().__init__(function)
        self.arguments = tuple(arguments)
        assert len(self.arguments) > 0

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking arguments to {self.function_name!r}",
            *(f"- {argument}" for argument in self.arguments),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionArgumentsTypeCheckingError):
            return super().__eq__(other) and self.arguments == other.arguments
        return NotImplemented


class FunctionDefaultArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(
        self, function: FunctionWithSignature, arguments: Iterable[InvalidDefaultArgument]
    ) -> None:
        super().__init__(function)
        self.default_arguments = tuple(arguments)
        assert len(self.default_arguments) > 0

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking default arguments of {self.function_name!r}",
            *(f"- {default_argument}" for default_argument in self.default_arguments),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionDefaultArgumentsTypeCheckingError):
            return super().__eq__(other) and self.default_arguments == other.default_arguments
        return NotImplemented


class FunctionReturnTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: FunctionWithSignature, ret: InvalidReturnValue) -> None:
        super().__init__(function)
        self.ret = ret

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking return value from {self.function_name!r}",
            f"- {self.ret}",
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionReturnTypeCheckingError):
            return super().__eq__(other) and self.ret == other.ret
        return NotImplemented
