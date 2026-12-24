from collections.abc import Callable, Mapping
import functools
import inspect
from inspect import BoundArguments, Parameter, Signature
import types
from typing import Any, Protocol, overload
import warnings

from typing_extensions import sentinel

from .check_type import check_type
from .errors import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    FunctionReturnTypeCheckingError,
    InvalidArgument,
    InvalidDefaultArgument,
    InvalidReturnValue,
)
from .utils import TypeAnnotation
from .warnings import DisabledTypeCheckingWarning

_Missing = sentinel("_Missing")


class _TypeCheckProtocol(Protocol):
    def __call__[**P, R](self, f: Callable[P, R], /) -> Callable[P, R]:
        raise NotImplementedError()


@overload
def type_check[**P, R](
    f: Callable[P, R], /, *, validate_arguments: bool = True, validate_return: bool = True
) -> Callable[P, R]: ...


@overload
def type_check(
    *, validate_arguments: bool = True, validate_return: bool = True
) -> _TypeCheckProtocol: ...


def type_check[**P, R](
    f: Callable[P, R] | _Missing = _Missing,
    *,
    validate_arguments: bool = True,
    validate_return: bool = True,
) -> Any:
    """
    Dynamically validate the arguments and return value of a function.

    It is possible to opt out of either with `validate_arguments=False` or `validate_return=False`.

    This offers fairly limited support, but will be extended in the future.
    It uses `check_type` under the hood, so both will grow together.
    """
    if f is _Missing:
        return functools.partial(
            _type_check, _validate_arguments=validate_arguments, _validate_return=validate_return
        )
    return _type_check(f, _validate_arguments=validate_arguments, _validate_return=validate_return)


def _type_check[**P, R](
    f: Callable[P, R],
    /,
    *,  # Arguments start with underscore to prevent shadowing.
    _validate_arguments: bool = True,
    _validate_return: bool = True,
) -> Callable[P, R]:
    if not inspect.isfunction(f):
        raise NotImplementedError(
            f"Currently, only functions are supported by `type_check`, got `{f!r}`."
        )
    if not _validate_arguments and not _validate_return:
        warnings.warn(
            f"Both `validate_arguments` and `validate_return` are set to `False`. `{f.__name__}` will not be type checked.",
            DisabledTypeCheckingWarning,
            stacklevel=3,
        )
        return f
    signature = inspect.signature(f)
    if _validate_arguments:
        validate_default_arguments(f, signature=signature)

    @functools.wraps(f)
    def validate_function(*args: P.args, **kwargs: P.kwargs) -> R:
        if _validate_arguments:
            validate_arguments(f, args=args, kwargs=kwargs, signature=signature)
        return_value = f(*args, **kwargs)
        if _validate_return:
            validate_return_value(f, return_value, signature=signature)
        return return_value

    return validate_function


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
    binding = bind_arguments(f, args, kwargs, signature=signature)
    invalid_arguments = [
        argument
        for name, parameter in signature.parameters.items()
        if (argument := invalid_argument(parameter, binding.arguments[name])) is not None
    ]
    if invalid_arguments:
        raise FunctionArgumentsTypeCheckingError(f, invalid_arguments)


def bind_arguments(
    f: types.FunctionType,
    /,
    args: tuple[object, ...],
    kwargs: Mapping[str, object],
    *,
    signature: Signature,
) -> BoundArguments:
    try:
        binding = signature.bind(*args, **kwargs)
        binding.apply_defaults()
    except TypeError as e:
        raise FunctionBindingError(f, e) from e

    return binding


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
