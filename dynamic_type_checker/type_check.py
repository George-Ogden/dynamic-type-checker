from collections.abc import Callable, Iterable
from dataclasses import dataclass
import functools
import inspect
from inspect import Parameter

from .check_type import check_type
from .errors import DynamicTypeCheckingError


@dataclass(frozen=True)
class InvalidArgument:
    parameter: Parameter
    argument: object


class FunctionTypeCheckingError(DynamicTypeCheckingError): ...


class FunctionArgumentsTypeCheckingError(DynamicTypeCheckingError):
    def __init__(self, arguments: Iterable[InvalidArgument]) -> None:
        self.arguments = tuple(arguments)
        assert len(self.arguments) > 0


def type_check[**P, R](f: Callable[P, R], /) -> Callable[P, R]:
    if not inspect.isfunction(f):
        raise TypeError(f"Currently, only functions are supported by `type_check`, got {f!r}.")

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
            raise FunctionArgumentsTypeCheckingError(invalid_arguments)
        return_value = f(*args, **kwargs)
        return return_value

    return check_function


def check_parameter(parameter: Parameter, argument: object) -> bool:
    return parameter.kind in (Parameter.VAR_KEYWORD, Parameter.VAR_POSITIONAL) or check_type(
        parameter.annotation, argument
    )
