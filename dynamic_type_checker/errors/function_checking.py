from __future__ import annotations

from collections.abc import Callable, Generator, Iterable, Iterator
import contextlib
import inspect
import types
from typing import TYPE_CHECKING, ClassVar, Self

import attrs
from attrs import field

from ..utils import FunctionArguments, TypeAnnotation, format_value, quote, quote_value
from .base import DynamicTypeCheckingError

if TYPE_CHECKING:
    from ..wrapped_types.binding import ParameterBinding
    from ..wrapped_types.callable import CallableType
    from ..wrapped_types.function_annotations import Parameter, ReturnAnnotation
    from ..wrapped_types.overload import OverloadedFunctionType


@attrs.frozen(repr=True, slots=True)
class InvalidArgument:
    binding: ParameterBinding

    @classmethod
    def _from_parameter(cls, parameter: inspect.Parameter, argument: object) -> Self:
        from ..wrapped_types.binding import ParameterBinding
        from ..wrapped_types.function_annotations import Parameter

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
        typ: CallableType,
        auxiliary_error: FunctionTypeCheckingAuxiliaryError | None = None,
    ) -> None:
        self.function = f
        self.typ = typ
        self.error = auxiliary_error

    @classmethod
    @contextlib.contextmanager
    def wrap_auxiliary_error(cls, f: types.FunctionType, /, typ: CallableType) -> Generator[None]:
        try:
            yield
        except FunctionTypeCheckingAuxiliaryError as e:
            raise type(e).main_error(f, typ, e) from None

    @classmethod
    def _from_function(
        cls,
        f: types.FunctionType,
        /,
        auxiliary_error: FunctionTypeCheckingAuxiliaryError | None = None,
    ) -> Self:
        from ..wrapped_types.callable import CallableType

        return cls(f, CallableType.from_function(f), auxiliary_error)

    @property
    def function_name(self) -> str:
        return self.function.__name__

    @property
    def signature_info(self) -> str:
        return f"Signature is `{self.function_name}{self.typ.python_signature}`"

    def error_components(self) -> tuple[str, ...]:
        extra_components = (
            () if self.error is None else self.error.error_components(self.function_name)
        )
        return (*extra_components, self.signature_info)

    def __str__(self) -> str:
        return str.join("\n", self.error_components())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.function == other.function and (
                self.error == other.error
                or (type(self.error) is type(other.error) and str(self.error) == str(other.error))
            )
        return NotImplemented


class FunctionTypeCheckingAuxiliaryError(DynamicTypeCheckingError):
    main_error: ClassVar[
        Callable[[types.FunctionType, CallableType, Self], FunctionTypeCheckingError]
    ] = FunctionTypeCheckingError

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return ()


class FunctionBindingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, arguments: FunctionArguments, /, type_error: TypeError) -> None:
        self.arguments = arguments
        self.extra_error = type_error

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error binding arguments in call `{function_name}{self.arguments}`",
            f'"{self.extra_error}"',
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.extra_error == other.extra_error
        return NotImplemented


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(
        self, invalid_arguments: InvalidArguments, call_arguments: FunctionArguments
    ) -> None:
        self.invalid_arguments = invalid_arguments
        self.call_arguments = call_arguments

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error while type checking arguments in call `{function_name}{self.call_arguments}`",
            *(f"- {argument}" for argument in self.invalid_arguments),
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.invalid_arguments == other.invalid_arguments
        return NotImplemented


class FunctionDefaultArgumentsTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, arguments: Iterable[InvalidDefaultArgument], /) -> None:
        self.default_arguments = tuple(arguments)
        assert len(self.default_arguments) > 0

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error while type checking default arguments of {function_name!r}",
            *(f"- {default_argument}" for default_argument in self.default_arguments),
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.default_arguments == other.default_arguments
        return NotImplemented


class FunctionReturnTypeCheckingError(FunctionTypeCheckingAuxiliaryError):
    def __init__(self, return_value: InvalidReturnValue) -> None:
        self.return_value = return_value

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            f"Error while type checking return value from {function_name!r}",
            f"- {self.return_value}",
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return self.return_value == other.return_value
        return NotImplemented


class OverloadTypeCheckingError(FunctionTypeCheckingError):
    typ: OverloadedFunctionType

    @property
    def overload_info_components(self) -> tuple[str, ...]:
        return (
            "The overloads are",
            *(
                f"{overload.display_index}. `{self.function_name}{overload}`"
                for overload in self.typ.overloaded_signatures
            ),
        )

    def error_components(self) -> tuple[str, ...]:
        extra_components = (
            () if self.error is None else self.error.error_components(self.function_name)
        )
        return (*extra_components, *self.overload_info_components)


class OverloadTypeCheckingAuxiliaryError(FunctionTypeCheckingAuxiliaryError):
    main_error: ClassVar[
        Callable[[types.FunctionType, CallableType, Self], FunctionTypeCheckingError]
    ] = OverloadTypeCheckingError


class OverloadReturnTypeCheckingError(
    FunctionReturnTypeCheckingError, OverloadTypeCheckingAuxiliaryError
):
    def __init__(
        self, return_value: InvalidReturnValue, overload_binding_display_index: int
    ) -> None:
        super().__init__(return_value)
        self.overload_binding_display_index = overload_binding_display_index

    @classmethod
    def from_function_error(
        cls, e: FunctionReturnTypeCheckingError, /, overload_binding_display_index: int
    ) -> Self:
        return cls(e.return_value, overload_binding_display_index)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return (
                super().__eq__(other)
                and self.overload_binding_display_index == other.overload_binding_display_index
            )
        return NotImplemented

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            *super().error_components(function_name),
            f"Arguments matched overload {self.overload_binding_display_index}",
        )


class OverloadDefaultArgumentsTypeCheckingError(
    FunctionDefaultArgumentsTypeCheckingError, OverloadTypeCheckingAuxiliaryError
):
    def __init__(
        self, arguments: Iterable[InvalidDefaultArgument], /, overload_binding_display_index: int
    ) -> None:
        super().__init__(arguments)
        self.overload_binding_display_index = overload_binding_display_index

    @classmethod
    def from_function_error(
        cls, e: FunctionDefaultArgumentsTypeCheckingError, /, overload_binding_display_index: int
    ) -> Self:
        return cls(e.default_arguments, overload_binding_display_index)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, type(self)):
            return (
                super().__eq__(other)
                and self.overload_binding_display_index == other.overload_binding_display_index
            )
        return NotImplemented

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (
            *super().error_components(function_name),
            f"This happens in overload {self.overload_binding_display_index}",
        )


class NoMatchingOverloadError(OverloadTypeCheckingAuxiliaryError):
    def __init__(self, arguments: FunctionArguments, /) -> None:
        self.arguments = arguments

    def error_components(self, function_name: str) -> tuple[str, ...]:
        return (f"No overload matched `{function_name}{self.arguments}`",)
