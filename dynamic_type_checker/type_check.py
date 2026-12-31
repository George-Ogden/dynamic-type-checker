from collections.abc import Callable
import types
import typing
from typing import Any, Protocol, overload
import warnings

import wrapt

from .utils import _Missing, quote_value
from .warnings import DisabledTypeCheckingWarning
from .wrapped_types.callable import CallableType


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
        return wrapt.partial(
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
    if not isinstance(f, (types.FunctionType, classmethod, staticmethod)):
        raise NotImplementedError(
            f"Currently, only functions are supported by `type_check`, got {quote_value(f)}."
        )
    function = getattr(f, "__func__", f)
    if function is typing._overload_dummy:  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]
        raise ValueError(
            "Trying to type check an overload. Add `type_check` on the definition with the implementation and all overloads will be checked."
        )
    if not _validate_arguments and not _validate_return:
        warn_disabled_type_checking(
            f.__qualname__, "Both `validate_arguments` and `validate_return` are set to `False`."
        )
        return f
    if (
        getattr(f, "__no_type_check__", False) is True
        or getattr(function, "__no_type_check__", False) is True
    ):
        warn_disabled_type_checking(
            f.__qualname__, "Trying to type check a function decorated with `@no_type_check`."
        )
        return f

    callable_type = CallableType.from_callable(
        function, ignore_parameters=not _validate_arguments, ignore_return=not _validate_return
    )
    return callable_type.wrap(f)


def warn_disabled_type_checking(function_name: str, /, extra_msg: str) -> None:
    assert extra_msg.endswith(".")
    warnings.warn(
        f"{extra_msg} `{function_name}` will not be type checked.",
        DisabledTypeCheckingWarning,
        stacklevel=4,
    )
