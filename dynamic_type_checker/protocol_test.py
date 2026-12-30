# mypy: disable-error-code="abstract,type-abstract"
from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

import pytest as pt
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError, FunctionTypeCheckingError
from .errors.function_checking import FunctionBindingError, FunctionReturnTypeCheckingError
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


@pt.mark.typed
def test_runtime_checkable_flat_protocol(subtests: pt.Subtests) -> None:
    @runtime_checkable
    class RuntimeCheckableFlatProtocol(Protocol):
        def number(self) -> int:
            raise NotImplementedError()

        def letter(self) -> str:
            raise NotImplementedError()

    class AllCorrectSubclass(RuntimeCheckableFlatProtocol):
        def number(self) -> int:
            return 3

        def letter(self) -> str:
            return "x"

    class AllCorrectImplementation:
        def number(self) -> int:
            return 3

        def letter(self) -> str:
            return "x"

    class IncorrectImplementation:
        def number(self) -> str:
            return "3"

        def letter(self, word: str) -> str:
            return word[:1]

    class PartialImplementation:
        def number(self) -> int:
            return 3

    class MissingImplementation:
        def other_function(self) -> None: ...

    class SneakyImplementation:
        def __init__(self) -> None:
            self.number = lambda: 7
            self.letter = lambda: "v"

    class BadSneakyImplementation:
        def __init__(self) -> None:
            self.number = 7
            self.letter = "v"

    class DecoratorImplementation:
        @classmethod
        def number(cls) -> int:
            return -5

        @staticmethod
        def letter() -> str:
            return "n"

    with subtests.test("correct subclass"):
        correct = AllCorrectImplementation()
        validate_protocol(RuntimeCheckableFlatProtocol, correct, lambda obj: obj.number(), 3)
        validate_protocol(RuntimeCheckableFlatProtocol, correct, lambda obj: obj.letter(), "x")

    with subtests.test("correct implementation"):
        correct = AllCorrectImplementation()
        validate_protocol(RuntimeCheckableFlatProtocol, correct, lambda obj: obj.number(), 3)
        validate_protocol(RuntimeCheckableFlatProtocol, correct, lambda obj: obj.letter(), "x")

    with subtests.test("partial implementation"):
        partial = PartialImplementation()
        validate_protocol(
            RuntimeCheckableFlatProtocol, partial, lambda obj: None, ProtocolInstanceCheckError
        )

    with subtests.test("missing implementation"):
        missing = MissingImplementation()
        validate_protocol(
            RuntimeCheckableFlatProtocol, missing, lambda obj: None, ProtocolInstanceCheckError
        )

    with subtests.test("sneaky"):
        sneaky = SneakyImplementation()
        validate_protocol(RuntimeCheckableFlatProtocol, sneaky, lambda obj: obj.number(), 7)
        validate_protocol(RuntimeCheckableFlatProtocol, sneaky, lambda obj: obj.letter(), "v")

    with subtests.test("bad sneaky"):
        bad_sneaky = BadSneakyImplementation()
        validate_protocol(
            RuntimeCheckableFlatProtocol, bad_sneaky, lambda obj: None, ProtocolInstanceCheckError
        )

    with subtests.test("descriptor"):
        decorator = DecoratorImplementation()
        validate_protocol(RuntimeCheckableFlatProtocol, decorator, lambda obj: obj.number(), -5)
        validate_protocol(RuntimeCheckableFlatProtocol, decorator, lambda obj: obj.letter(), "n")

    with subtests.test("incorrect"):
        incorrect = IncorrectImplementation()
        validate_protocol(
            RuntimeCheckableFlatProtocol,
            incorrect,
            lambda obj: obj.number(),
            FunctionReturnTypeCheckingError,
        )
        validate_protocol(
            RuntimeCheckableFlatProtocol,
            incorrect,
            lambda obj: obj.letter(),  # mypy: ignore[call-arg]  # ty: ignore[missing-argument]
            TypeError,
        )
        validate_protocol(
            RuntimeCheckableFlatProtocol,
            incorrect,
            lambda obj: obj.letter("none"),
            FunctionBindingError,
        )
