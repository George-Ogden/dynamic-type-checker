from collections.abc import Callable, Iterable
from dataclasses import dataclass
import functools
import inspect
from inspect import Parameter, Signature
import types

from .check_type import check_type
from .errors import DynamicTypeCheckingError
from .utils import TypeAnnotation, format_type


@dataclass(frozen=True, repr=True)
class InvalidArgument:
    parameter: Parameter
    argument: object

    def __str__(self) -> str:
        if self.parameter.kind is Parameter.VAR_KEYWORD:
            assert isinstance(self.argument, dict)
            formatted_argument = (
                f"({str.join(', ', (f'{k}={v!r}' for k, v in self.argument.items()))})"
            )
        else:
            formatted_argument = repr(self.argument)
        return f"Parameter `{self.parameter}` received `{formatted_argument}`"


@dataclass(frozen=True, repr=True)
class InvalidDefault:
    parameter: Parameter
    default: object

    def __str__(self) -> str:
        return f"Parameter `{self.parameter.replace(default=Parameter.empty)}` has default `{self.default!r}`"


@dataclass(frozen=True, repr=True)
class InvalidReturn:
    annotation: TypeAnnotation
    ret: object

    def __str__(self) -> str:
        return f"Return expected `{format_type(self.annotation)}`, received `{self.ret!r}`"


class FunctionTypeCheckingError(DynamicTypeCheckingError):
    def __init__(self, function: types.FunctionType, *, extra_msg: str = "") -> None:
        self.function = function

    @property
    def signature(self) -> Signature:
        return inspect.signature(self.function)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionTypeCheckingError):
            return self.function == other.function
        return NotImplemented


class FunctionBindingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, type_error: TypeError) -> None:
        super().__init__(function)
        self.extra_error = type_error

    def __str__(self) -> str:
        error_components = (
            f"Error binding arguments to {self.function.__name__!r}",
            str(self.extra_error),
            f"Signature is `{self.function.__name__}{self.signature}`",
        )
        return str.join("\n", error_components)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionBindingError):
            return super().__eq__(other) and self.extra_error == other.extra_error
        return NotImplemented


class FunctionDefaultArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, arguments: Iterable[InvalidDefault]) -> None:
        super().__init__(function)
        self.default_arguments = tuple(arguments)
        assert len(self.default_arguments) > 0

    def __str__(self) -> str:
        error_components = (
            f"Error while type checking default arguments of {self.function.__name__!r}",
            *(f"- {default_argument}" for default_argument in self.default_arguments),
            f"Signature is `{self.function.__name__}{self.signature}`",
        )
        return str.join("\n", error_components)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionDefaultArgumentsTypeCheckingError):
            return super().__eq__(other) and self.default_arguments == other.default_arguments
        return NotImplemented


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, arguments: Iterable[InvalidArgument]) -> None:
        super().__init__(function)
        self.arguments = tuple(arguments)
        assert len(self.arguments) > 0

    def __str__(self) -> str:
        error_components = (
            f"Error while type checking arguments to {self.function.__name__!r}",
            *(f"- {argument}" for argument in self.arguments),
            f"Signature is `{self.function.__name__}{self.signature}`",
        )
        return str.join("\n", error_components)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionArgumentsTypeCheckingError):
            return super().__eq__(other) and self.arguments == other.arguments
        return NotImplemented


class FunctionReturnTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, ret: InvalidReturn) -> None:
        super().__init__(function)
        self.ret = ret

    def __str__(self) -> str:
        error_components = (
            f"Error while type checking return value from {self.function.__name__!r}",
            f"- {self.ret}",
            f"Signature is `{self.function.__name__}{self.signature}`",
        )
        return str.join("\n", error_components)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionReturnTypeCheckingError):
            return super().__eq__(other) and self.ret == other.ret
        return NotImplemented


def type_check[**P, R](f: Callable[P, R], /) -> Callable[P, R]:
    if not inspect.isfunction(f):
        raise NotImplementedError(
            f"Currently, only functions are supported by `type_check`, got `{f!r}`."
        )
    signature = inspect.signature(f)
    invalid_arguments = [
        InvalidDefault(parameter, parameter.default)
        for parameter in signature.parameters.values()
        if parameter.default is not Parameter.empty
        and not check_parameter(parameter, parameter.default)
    ]
    if invalid_arguments:
        raise FunctionDefaultArgumentsTypeCheckingError(f, invalid_arguments)

    @functools.wraps(f)
    def check_function(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            binding = signature.bind(*args, **kwargs)
            binding.apply_defaults()
        except TypeError as e:
            raise FunctionBindingError(f, e) from e
        invalid_arguments = [
            InvalidArgument(parameter, argument)
            for name, parameter in signature.parameters.items()
            if not check_parameter(parameter, argument := binding.arguments[name])
        ]
        if invalid_arguments:
            raise FunctionArgumentsTypeCheckingError(f, invalid_arguments)
        return_value = f(*args, **kwargs)
        if signature.return_annotation is not Parameter.empty and not check_type(
            signature.return_annotation, return_value
        ):
            raise FunctionReturnTypeCheckingError(
                f, InvalidReturn(signature.return_annotation, return_value)
            )
        return return_value

    return check_function


def check_parameter(parameter: Parameter, argument: object) -> bool:
    if parameter.annotation is Parameter.empty:
        return True
    match parameter.kind:
        case Parameter.VAR_POSITIONAL:
            assert isinstance(argument, tuple)
            return all(check_type(parameter.annotation, arg) for arg in argument)
        case Parameter.VAR_KEYWORD:
            assert isinstance(argument, dict)
            return all(check_type(parameter.annotation, arg) for arg in argument.values())
        case _:
            return check_type(parameter.annotation, argument)
