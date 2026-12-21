from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
import functools
import inspect
from inspect import Parameter, Signature
import types

from .check_type import check_type
from .errors import DynamicTypeCheckingError
from .utils import TypeAnnotation, format_type


@dataclass(frozen=True, repr=True, slots=True)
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


@dataclass(frozen=True, repr=True, slots=True)
class InvalidDefaultArgument:
    parameter: Parameter
    default_value: object

    def __str__(self) -> str:
        return f"Parameter `{self.parameter.replace(default=Parameter.empty)}` has default `{self.default_value!r}`"


@dataclass(frozen=True, repr=True, slots=True)
class InvalidReturnValue:
    annotation: TypeAnnotation
    return_value: object

    def __str__(self) -> str:
        return f"Return expected `{format_type(self.annotation)}`, received `{self.return_value!r}`"


class FunctionTypeCheckingError(DynamicTypeCheckingError):
    def __init__(self, function: types.FunctionType, *, extra_msg: str = "") -> None:
        self.function = function

    @property
    def signature(self) -> Signature:
        return inspect.signature(self.function)

    @property
    def signature_info(self) -> str:
        return f"Signature is `{self.function.__name__}{self.signature}`"

    def error_components(self) -> tuple[str, ...]:
        return (self.signature_info,)

    def __str__(self) -> str:
        return str.join("\n", self.error_components())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionTypeCheckingError):
            return self.function == other.function
        return NotImplemented


class FunctionBindingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, type_error: TypeError) -> None:
        super().__init__(function)
        self.extra_error = type_error

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error binding arguments to {self.function.__name__!r}",
            str(self.extra_error),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionBindingError):
            return super().__eq__(other) and self.extra_error == other.extra_error
        return NotImplemented


class FunctionArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, arguments: Iterable[InvalidArgument]) -> None:
        super().__init__(function)
        self.arguments = tuple(arguments)
        assert len(self.arguments) > 0

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking arguments to {self.function.__name__!r}",
            *(f"- {argument}" for argument in self.arguments),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionArgumentsTypeCheckingError):
            return super().__eq__(other) and self.arguments == other.arguments
        return NotImplemented


class FunctionDefaultArgumentsTypeCheckingError(FunctionTypeCheckingError):
    def __init__(
        self, function: types.FunctionType, arguments: Iterable[InvalidDefaultArgument]
    ) -> None:
        super().__init__(function)
        self.default_arguments = tuple(arguments)
        assert len(self.default_arguments) > 0

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking default arguments of {self.function.__name__!r}",
            *(f"- {default_argument}" for default_argument in self.default_arguments),
            self.signature_info,
        )

    def __eq__(self, other: object) -> bool:
        if isinstance(other, FunctionDefaultArgumentsTypeCheckingError):
            return super().__eq__(other) and self.default_arguments == other.default_arguments
        return NotImplemented


class FunctionReturnTypeCheckingError(FunctionTypeCheckingError):
    def __init__(self, function: types.FunctionType, ret: InvalidReturnValue) -> None:
        super().__init__(function)
        self.ret = ret

    def error_components(self) -> tuple[str, ...]:
        return (
            f"Error while type checking return value from {self.function.__name__!r}",
            f"- {self.ret}",
            self.signature_info,
        )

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
    validate_default_arguments(f, signature=signature)

    @functools.wraps(f)
    def check_function(*args: P.args, **kwargs: P.kwargs) -> R:
        validate_arguments(f, args=args, kwargs=kwargs, signature=signature)
        return_value = f(*args, **kwargs)
        validate_return_value(f, return_value, signature=signature)
        return return_value

    return check_function


def validate_default_arguments(f: types.FunctionType, /, *, signature: Signature) -> None:
    invalid_arguments = [
        default_argument
        for parameter in signature.parameters.values()
        if (default_argument := invalid_default_argument(parameter)) is not None
    ]
    if invalid_arguments:
        raise FunctionDefaultArgumentsTypeCheckingError(f, invalid_arguments)


def invalid_default_argument(parameter: Parameter) -> InvalidDefaultArgument | None:
    if parameter.default is Parameter.empty or check_parameter(parameter, parameter.default):
        return None
    return InvalidDefaultArgument(parameter, parameter.default)


def validate_arguments(
    f: types.FunctionType,
    /,
    args: tuple[object, ...],
    kwargs: Mapping[str, object],
    *,
    signature: Signature,
) -> None:
    try:
        binding = signature.bind(*args, **kwargs)
        binding.apply_defaults()
    except TypeError as e:
        raise FunctionBindingError(f, e) from e

    invalid_arguments = [
        argument
        for name, parameter in signature.parameters.items()
        if (argument := invalid_argument(parameter, binding.arguments[name])) is not None
    ]
    if invalid_arguments:
        raise FunctionArgumentsTypeCheckingError(f, invalid_arguments)


def invalid_argument(parameter: Parameter, argument: object) -> InvalidArgument | None:
    if check_parameter(parameter, argument):
        return None
    return InvalidArgument(parameter, argument)


def validate_return_value(f: types.FunctionType, /, ret: object, *, signature: Signature) -> None:
    if (return_value := invalid_return_value(signature.return_annotation, ret)) is not None:
        raise FunctionReturnTypeCheckingError(f, return_value)


def invalid_return_value(
    annotation: TypeAnnotation | type[inspect._empty], ret: object
) -> InvalidReturnValue | None:
    if check_annotation(annotation, ret):
        return None
    return InvalidReturnValue(annotation, ret)


def check_parameter(parameter: Parameter, argument: object) -> bool:
    match parameter.kind:
        case Parameter.VAR_POSITIONAL:
            assert isinstance(argument, tuple)
            return all(check_annotation(parameter.annotation, arg) for arg in argument)
        case Parameter.VAR_KEYWORD:
            assert isinstance(argument, dict)
            return all(check_annotation(parameter.annotation, arg) for arg in argument.values())
        case _:
            return check_annotation(parameter.annotation, argument)


def check_annotation(annotation: TypeAnnotation | type[inspect._empty], ret: object) -> bool:
    return annotation is Parameter.empty or check_type(annotation, ret)
