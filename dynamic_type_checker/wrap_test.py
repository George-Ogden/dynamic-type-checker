from collections.abc import Callable
from typing import Any, Literal, cast

import pytest as pt
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError
from .test_utils import (
    CallableProtocol,
    EmptyProtocol,
    NumberLetterCorrectSubclass,
    NumberLetterIncorrectImplementation,
    NumberLetterMissingImplementation,
    NumberLetterProtocol,
    binary_overloaded_function,
    no_argument_function,
    not_callable_protocol_function,
)
from .utils import TypeAnnotation
from .wrapped_types import ProtocolType, WrappedType
from .wrapped_types.callable import CallableType
from .wrapped_types.wrapped import Unwrappable


@pt.mark.parametrize(
    "annotation, value, expected",
    [
        (int, 3, "nothing"),
        (int, "4", "fail"),
        (NumberLetterProtocol, NumberLetterCorrectSubclass(), "wrap"),
        (NumberLetterProtocol, NumberLetterIncorrectImplementation(), "wrap"),
        (NumberLetterProtocol, NumberLetterMissingImplementation(), "fail"),
        (EmptyProtocol, None, "nothing"),
        (EmptyProtocol, NumberLetterMissingImplementation(), "wrap"),
    ],
)
def test_wrap_value(
    annotation: TypeAnnotation, value: object, expected: Literal["wrap", "fail", "nothing"]
) -> None:
    typ = WrappedType.validate(annotation)
    error = DynamicTypeCheckingError if expected == "fail" else None
    with check_for_errors(error):
        wrapped = typ.wrap(value)
    match expected:
        case "wrap":
            assert wrapped is not value
            assert wrapped == value
            assert isinstance(wrapped, Unwrappable)
        case "nothing":
            assert wrapped is value
        case "fail":
            ...


@pt.mark.parametrize(
    "typ, value, check",
    [
        (
            cast(ProtocolType, ProtocolType.from_annotation(NumberLetterProtocol)),
            NumberLetterIncorrectImplementation(),
            lambda x: x.number(),
        ),
        (
            cast(ProtocolType, ProtocolType.from_annotation(CallableProtocol)),
            not_callable_protocol_function,
            lambda f: f("name"),
        ),
        (CallableType.from_callable(no_argument_function), str, lambda f: f(7)),
        (
            CallableType.from_callable(binary_overloaded_function),
            binary_overloaded_function,
            lambda f: f(True, True),
        ),
    ],
)
def test_wrap_unwrap_value[T](typ: WrappedType[Any], value: T, check: Callable[[T], Any]) -> None:
    check(value)

    wrapped = typ.wrap(value)
    assert wrapped is not value

    with pt.raises(DynamicTypeCheckingError):
        check(wrapped)

    unwrapped = cast(Unwrappable, wrapped).__disable_wrapping__()

    assert unwrapped is not wrapped
    assert unwrapped is value
    check(unwrapped)  # ty: ignore[invalid-argument-type]
    check(wrapped)
