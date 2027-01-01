from typing import Literal

import pytest as pt
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError
from .test_utils import (
    EmptyProtocol,
    NumberLetterCorrectSubclass,
    NumberLetterIncorrectImplementation,
    NumberLetterMissingImplementation,
    RuntimeCheckableFlatProtocol,
)
from .utils import TypeAnnotation
from .wrapped_types import WrappedType


@pt.mark.parametrize(
    "annotation, value, expected",
    [
        (int, 3, "nothing"),
        (int, "4", "fail"),
        (RuntimeCheckableFlatProtocol, NumberLetterCorrectSubclass(), "wrap"),
        (RuntimeCheckableFlatProtocol, NumberLetterIncorrectImplementation(), "wrap"),
        (RuntimeCheckableFlatProtocol, NumberLetterMissingImplementation(), "fail"),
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
        case "nothing":
            assert wrapped is value
        case "fail":
            ...
