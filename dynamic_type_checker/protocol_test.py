# mypy: disable-error-code="abstract,type-abstract"
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

import pytest as pt
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError, FunctionTypeCheckingError
from .errors.function_checking import FunctionReturnTypeCheckingError
from .errors.protocol import ProtocolInstanceCheckError, ProtocolTypeCheckingError
from .wrapped_types.protocol import ProtocolType


def validate_protocol[T](
    protocol: type, object: T, validate: Callable[[T], Any], expected: Any
) -> None:

    typ = ProtocolType.from_annotation(protocol)
    error = (
        DynamicTypeCheckingError
        if isinstance(expected, ProtocolTypeCheckingError)
        or (isinstance(expected, type) and issubclass(expected, DynamicTypeCheckingError))
        else expected
    )
    assert typ is not None
    with check_for_errors(error) as e:
        value = validate(typ.wrap(object))
    if isinstance(expected, ProtocolTypeCheckingError):
        assert e.value == expected
    elif isinstance(expected, type):
        if isinstance(e.value, FunctionTypeCheckingError):
            assert type(e.value.error) == expected
        else:
            assert type(e.value) == expected
    else:
        assert value == expected


@runtime_checkable
class RuntimeCheckableFlatProtocol(Protocol):
    def number(self) -> int:
        raise NotImplementedError()

    def letter(self) -> str:
        raise NotImplementedError()


class NumberLetterCorrectSubclass(RuntimeCheckableFlatProtocol):
    def number(self) -> int:
        return 3

    def letter(self) -> str:
        return "x"


class NumberLetterCorrectImplementation:
    def number(self) -> int:
        return 3

    def letter(self) -> str:
        return "x"


class NumberLetterIncorrectImplementation:
    def number(self) -> str:
        return "3"

    def letter(self, word: str) -> str:
        return word[:1]


class NumberLetterPartialImplementation:
    def number(self) -> int:
        return 3


class NumberLetterMissingImplementation:
    def other_function(self) -> None: ...


class NumberLetterInstanceImplementation:
    def __init__(self) -> None:
        self.number = lambda: 7
        self.letter = lambda: "v"


class NumberLetterInvalidTypeImplementation:
    def __init__(self) -> None:
        self.number = 7
        self.letter = "v"


class NumberLetterDecoratorImplementation:
    @classmethod
    def number(cls) -> int:
        return -5

    @staticmethod
    def letter() -> str:
        return "n"


class NumberLetterSubtypeImplementation:
    def number(self, x: int | str = 0) -> int | str:
        return x

    def letter(self, x: int | str = "x") -> int | str:
        return x


correct_subclass = NumberLetterCorrectSubclass()
correct = NumberLetterCorrectImplementation()
incorrect = NumberLetterIncorrectImplementation()
partial = NumberLetterPartialImplementation()
missing = NumberLetterMissingImplementation()
instance = NumberLetterInstanceImplementation()
invalid_type = NumberLetterInvalidTypeImplementation()
decorator = NumberLetterDecoratorImplementation()
subtype = NumberLetterSubtypeImplementation()


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (correct, lambda obj: obj.number(), 3),
        (correct, lambda obj: obj.letter(), "x"),
        (correct_subclass, lambda obj: obj.number(), 3),
        (correct_subclass, lambda obj: obj.letter(), "x"),
        (partial, lambda obj: None, ProtocolInstanceCheckError),
        (missing, lambda obj: None, ProtocolInstanceCheckError),
        (instance, lambda obj: obj.number(), 7),
        (instance, lambda obj: obj.letter(), "v"),
        (invalid_type, lambda obj: None, ProtocolInstanceCheckError),
        (decorator, lambda obj: obj.number(), -5),
        (decorator, lambda obj: obj.letter(), "n"),
        (incorrect, lambda obj: obj.number(), FunctionReturnTypeCheckingError),
        (
            incorrect,
            lambda obj: obj.letter(),  # mypy: ignore[call-arg]
            TypeError,
        ),
        (incorrect, lambda obj: obj.letter("none"), "n"),
        (subtype, lambda obj: obj.letter(), "x"),
        (subtype, lambda obj: obj.number(), 0),
        (subtype, lambda obj: obj.letter(10), 10),
        (subtype, lambda obj: obj.number("m"), "m"),
    ],
)
def test_runtime_checkable_flat_protocol[T](
    object: T, validation: Callable[[T], Any], expected: Any
) -> None:
    validate_protocol(RuntimeCheckableFlatProtocol, object, validation, expected)
