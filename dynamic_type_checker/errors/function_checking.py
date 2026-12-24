from __future__ import annotations

from collections.abc import Iterable
import inspect
import types
from typing import TYPE_CHECKING, Self

import attrs

from ..utils import TypeAnnotation, format_value, quote, quote_value
from .base import DynamicTypeCheckingError

if TYPE_CHECKING:
    from ..wrapped_types.signature import Parameter, ParameterBinding, ReturnAnnotation, Signature


@attrs.frozen(repr=True, slots=True)
class FunctionWithSignature:
    function: types.FunctionType
    signature: inspect.Signature

    @classmethod
    def from_function(cls, function: types.FunctionType, /) -> Self:
        return cls(function, inspect.signature(function))


@attrs.frozen(repr=True, slots=True)
class InvalidArgument:
    binding: ParameterBinding

    @classmethod
    def _from_parameter(cls, parameter: inspect.Parameter, argument: object) -> Self:
        from ..wrapped_types.signature import Parameter, ParameterBinding

        return cls(ParameterBinding(Parameter.from_parameter(parameter), argument))

    @property
    def parameter(self) -> Parameter:
        return self.binding.parameter

    @property
    def argument(self) -> object:
        return self.binding.argument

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
    parameter: Parameter

    @classmethod
    def _from_parameter(cls, parameter: inspect.Parameter) -> Self:
        from ..wrapped_types.signature import Parameter

        return cls(Parameter.from_parameter(parameter))

    @property
    def python_parameter(self) -> inspect.Parameter:
        return self.parameter.python_parameter

    @property
    def default(self) -> object:
        return self.parameter.default

    def __str__(self) -> str:
        return f"Parameter {quote(self.python_parameter.replace(default=inspect._empty))} has default {quote_value(self.default)}"


@attrs.frozen(repr=True, slots=True)
class InvalidReturnValue:
    annotation: ReturnAnnotation
    return_value: object

    @classmethod
    def _from_annotation(cls, annotation: TypeAnnotation, return_value: object) -> Self:
        from ..wrapped_types.signature import ReturnAnnotation

        return cls(ReturnAnnotation.from_annotation(annotation), return_value)

    def __str__(self) -> str:
        return f"Return expected {quote(self.annotation.typ)}, received {quote_value(self.return_value)}"


class FunctionTypeCheckingError(DynamicTypeCheckingError):
    def __init__(self, signature: Signature, /, *, extra_msg: str = "") -> None:
        self.signature = signature

    @property
    def function(self) -> types.FunctionType:
        return self.signature.python_function  # mypy: ignore[return-value]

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
    def __init__(self, function: Signature, type_error: TypeError) -> None:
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
    def __init__(self, function: Signature, arguments: Iterable[InvalidArgument]) -> None:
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
    def __init__(self, function: Signature, arguments: Iterable[InvalidDefaultArgument]) -> None:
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
    def __init__(self, function: Signature, ret: InvalidReturnValue) -> None:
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
