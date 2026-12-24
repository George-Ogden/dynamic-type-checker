from __future__ import annotations

from collections.abc import Generator, Iterable, Iterator
import contextlib
import inspect
import types
from typing import TYPE_CHECKING, Self

import attrs
from attrs import field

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
class InvalidArguments:
    arguments: tuple[InvalidArgument, ...] = field(converter=tuple)

    def __attrs_post_init__(self) -> None:
        assert len(self) > 0

    def __iter__(self) -> Iterator[InvalidArgument]:
        return iter(self.arguments)

    def __len__(self) -> int:
        return len(self.arguments)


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
class InvalidDefaultArguments:
    arguments: tuple[InvalidDefaultArgument, ...] = field(converter=tuple)

    def __attrs_post_init__(self) -> None:
        assert len(self) > 0

    def __iter__(self) -> Iterator[InvalidDefaultArgument]:
        return iter(self.arguments)

    def __len__(self) -> int:
        return len(self.arguments)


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
    def __init__(
        self,
        f: types.FunctionType,
        /,
        signature: Signature,
        auxiliary_error: FunctionTypeCheckingAuxiliaryError | None = None,
    ) -> None:
        self.function = f
        self.signature = signature
        self.error = auxiliary_error

    @classmethod
    @contextlib.contextmanager
    def wrap_auxiliary_error(
        cls, f: types.FunctionType, /, signature: Signature
    ) -> Generator[None]:
        try:
            yield
        except FunctionTypeCheckingAuxiliaryError as e:
            raise cls(f, signature, e) from e

    @classmethod
    def _from_function(
        cls,
        f: types.FunctionType,
        /,
        auxiliary_error: FunctionTypeCheckingAuxiliaryError | None = None,
    ) -> Self:
        from ..wrapped_types.signature import Signature

        return cls(f, Signature.from_function(f), auxiliary_error)

    @property
    def function_name(self) -> str:
        return self.function.__name__

    @property
    def signature_info(self) -> str:
        return f"Signature is `{self.function_name}{self.signature}`"

    def error_components(self) -> tuple[str, ...]:
        extra_components = (
            () if self.error is None else self.error.error_components(self.function_name)
        )
        return (*extra_components, self.signature_info)

    def __str__(self) -> str:
        return str.join("\n", self.error_components())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionTypeCheckingError):
            return self.function == other.function and self.error == other.error
        return NotImplemented


class FunctionTypeCheckingAuxiliaryError(DynamicTypeCheckingError):
    def error_components(self, function_name: str) -> tuple[str, ...]:
        return ()


class FunctionBindingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, type_error: TypeError) -> None:
        self.extra_error = type_error

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (f"Error binding arguments to {function_name!r}", str(self.extra_error))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionBindingError):
            return self.extra_error == other.extra_error
        return NotImplemented


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, arguments: InvalidArguments) -> None:
        self.arguments = arguments

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error while type checking arguments to {function_name!r}",
            *(f"- {argument}" for argument in self.arguments),
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionArgumentsTypeCheckingError):
            return self.arguments == other.arguments
        return NotImplemented


class FunctionDefaultArgumentsTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, arguments: Iterable[InvalidDefaultArgument]) -> None:
        self.default_arguments = tuple(arguments)
        assert len(self.default_arguments) > 0

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error while type checking default arguments of {function_name!r}",
            *(f"- {default_argument}" for default_argument in self.default_arguments),
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionDefaultArgumentsTypeCheckingError):
            return self.default_arguments == other.default_arguments
        return NotImplemented


class FunctionReturnTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, ret: InvalidReturnValue) -> None:
        self.ret = ret

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (f"Error while type checking return value from {function_name!r}", f"- {self.ret}")

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionReturnTypeCheckingError):
            return self.ret == other.ret
        return NotImplemented
