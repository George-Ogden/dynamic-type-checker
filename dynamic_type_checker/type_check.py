from collections.abc import Callable, Iterable
from dataclasses import dataclass
import functools
import inspect
from inspect import Parameter, Signature
import types

from .check_type import check_type
from .errors import DynamicTypeCheckingError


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
        return f"`{self.parameter}` received `{formatted_argument}`"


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


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, arguments: Iterable[InvalidArgument]) -> None:
        super().__init__(function)
        self.arguments = tuple(arguments)
        assert len(self.arguments) > 0

    def __str__(self) -> str:
        error_components = (
            f"Error while type checking parameters of {self.function.__name__!r}:",
            *(f"- {argument}" for argument in self.arguments),
            f"Signature is `{self.signature}`",
        )
        return str.join("\n", error_components)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionArgumentsTypeCheckingError):
            return super().__eq__(other) and self.arguments == other.arguments
        return NotImplemented


def type_check[**P, R](f: Callable[P, R], /) -> Callable[P, R]:
    if not inspect.isfunction(f):
        raise TypeError(f"Currently, only functions are supported by `type_check`, got `{f!r}`.")

    @functools.wraps(f)
    def check_function(*args: P.args, **kwargs: P.kwargs) -> R:
        signature = inspect.signature(f)
        binding = signature.bind(*args, **kwargs)
        binding.apply_defaults()
        invalid_arguments = [
            InvalidArgument(parameter, argument)
            for name, parameter in signature.parameters.items()
            if not check_parameter(parameter, argument := binding.arguments[name])
        ]
        if invalid_arguments:
            raise FunctionArgumentsTypeCheckingError(f, invalid_arguments)
        return_value = f(*args, **kwargs)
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
