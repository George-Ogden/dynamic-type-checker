# mypy: disable-error-code="abstract,type-abstract"
# ty: ignore[useless-overload-body]
from collections.abc import Callable, Collection, Sequence, Sized
import inspect
import typing
from typing import Any, Protocol, overload, runtime_checkable

import pytest as pt
from utils.test_utils import check_for_errors

from .errors import DynamicTypeCheckingError, FunctionTypeCheckingError
from .errors.function_checking import (
    FunctionReturnTypeCheckingError,
    OverloadReturnTypeCheckingError,
)
from .errors.protocol import ProtocolIsInstanceCheckError, ProtocolTypeCheckingError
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
        wrapped = typ.wrap(object)
        value = validate(wrapped)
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
    def __init__(self, attrs: dict[str, Any] | None = None) -> None:
        if attrs is None:
            attrs = {}
        for k, v in attrs.items():
            setattr(self, k, v)

    def number(self) -> int:
        return 3

    def letter(self) -> str:
        return "x"

    def extra(self) -> None:
        return None


class NumberLetterCorrectImplementation:
    def number(self) -> int:
        return 3

    def letter(self) -> str:
        return "x"

    def __call__(self, x: str) -> int:
        return len(x)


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


correct_number_letter_subclass = NumberLetterCorrectSubclass()
correct_number_letter = NumberLetterCorrectImplementation()
incorrect_number_letter = NumberLetterIncorrectImplementation()
partial_number_letter = NumberLetterPartialImplementation()
missing_number_letter = NumberLetterMissingImplementation()
instance_number_letter = NumberLetterInstanceImplementation()
invalid_type_number_letter = NumberLetterInvalidTypeImplementation()
decorator_number_letter = NumberLetterDecoratorImplementation()
number_letter_subtype = NumberLetterSubtypeImplementation()


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (correct_number_letter, lambda obj: obj.number(), 3),
        (correct_number_letter, lambda obj: obj.letter(), "x"),
        (correct_number_letter_subclass, lambda obj: obj.number(), 3),
        (correct_number_letter_subclass, lambda obj: obj.letter(), "x"),
        (partial_number_letter, lambda _: None, ProtocolIsInstanceCheckError),
        (missing_number_letter, lambda _: None, ProtocolIsInstanceCheckError),
        (instance_number_letter, lambda _: None, ProtocolIsInstanceCheckError),
        (invalid_type_number_letter, lambda obj: None, ProtocolIsInstanceCheckError),
        (decorator_number_letter, lambda obj: obj.number(), -5),
        (decorator_number_letter, lambda obj: obj.letter(), "n"),
        (incorrect_number_letter, lambda obj: obj.number(), FunctionReturnTypeCheckingError),
        (
            incorrect_number_letter,
            lambda obj: obj.letter(),  # mypy: ignore[call-arg]
            TypeError,
        ),
        (incorrect_number_letter, lambda obj: obj.letter("none"), "n"),
        (number_letter_subtype, lambda obj: obj.letter(), "x"),
        (number_letter_subtype, lambda obj: obj.number(), 0),
        (number_letter_subtype, lambda obj: obj.letter(10), 10),
        (number_letter_subtype, lambda obj: obj.number("m"), "m"),
        (correct_number_letter_subclass, lambda obj: obj.extra(), None),
        (
            NumberLetterCorrectSubclass(dict(x=1)),
            lambda obj: obj.x,  # mypy: ignore[attr-defined]
            1,
        ),
        (
            NumberLetterCorrectSubclass(dict(y="no")),
            lambda obj: obj.y,  # mypy: ignore[attr-defined]
            "no",
        ),
        (correct_number_letter, lambda obj: obj("abcd"), 4),
        (None, lambda _: None, ProtocolIsInstanceCheckError),
    ],
)
def test_runtime_checkable_flat_protocol[T](
    object: T, validation: Callable[[T], Any], expected: Any
) -> None:
    validate_protocol(RuntimeCheckableFlatProtocol, object, validation, expected)


class IdentityProtocol(Protocol):
    def identity(self) -> float:
        raise NotImplementedError()


@runtime_checkable
class CombineProtocol(Protocol):
    def combine(self, left: float, right: float, /) -> float:
        raise NotImplementedError()


class MonoidProtocol(IdentityProtocol, CombineProtocol, Protocol): ...


class AdditiveMonoid:
    def identity(self) -> float:
        return 0.0

    def combine(self, a: float, b: float, /) -> float:
        return a + b


class DividingMonoid:
    def combine(self, left: float, right: float) -> float:
        return left / right


class AndMonoid:
    def identity(self) -> bool:
        return False

    def combine(self, left: int, right: int) -> bool:
        return bool(left and right)


additive_monoid = AdditiveMonoid()
dividing_monoid = DividingMonoid()
and_monoid = AndMonoid()


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (additive_monoid, lambda obj: obj.identity(), 0.0),
        (additive_monoid, AdditiveMonoid.identity, 0.0),
        (additive_monoid, lambda obj: obj.combine(2.0, 3.0), 5.0),
        (additive_monoid, lambda obj: obj.combine(1.0, 1j), 1 + 1j),  # mypy: ignore[arg-type]
        (dividing_monoid, lambda obj: None, ProtocolIsInstanceCheckError),
        (and_monoid, lambda obj: obj.identity(), FunctionReturnTypeCheckingError),
        (and_monoid, lambda obj: obj.combine(2, 3), True),
        (
            and_monoid,
            lambda obj: obj.combine(2.0, 3.5),  # mypy: ignore[arg-type]
            FunctionReturnTypeCheckingError,
        ),
        (and_monoid, lambda obj: obj.combine(left=2.0, right=3.5), True),  # mypy: ignore[arg-type]
        (and_monoid, lambda obj: obj.combine(2.0, None), False),  # mypy: ignore[arg-type]
    ],
)
def test_non_runtime_checkable_nested_protocol[T](
    object: T, validation: Callable[[T], Any], expected: Any
) -> None:
    validate_protocol(MonoidProtocol, object, validation, expected)


class CallableProtocol(Protocol):
    def __call__(self, name: str) -> int:
        raise NotImplementedError()


def callable_protocol_function(name: Sized) -> int:
    return len(name)


def not_callable_protocol_function(name: Sized) -> float:
    return len(name) + 0.0


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (callable_protocol_function, lambda f: f("name"), 4),
        (callable_protocol_function, lambda f: f([1, 2, 3]), 3),
        (not_callable_protocol_function, lambda f: f([1, 2, 3]), 3.0),
        (not_callable_protocol_function, lambda f: f("str"), FunctionReturnTypeCheckingError),
        (len, lambda f: f("yes"), 3),
        (lambda s: None, lambda f: f("yes"), FunctionReturnTypeCheckingError),
        (lambda s: None, lambda f: f([]), None),
        (lambda s: ord(s[0]), lambda f: f("good"), ord("g")),
    ],
)
def test_callable_protocol[T](object: T, validation: Callable[[T], Any], expected: Any) -> None:
    validate_protocol(CallableProtocol, object, validation, expected)


class OverloadedProtocol(Protocol):
    @overload
    def mirror(self, x: int, /) -> int:
        raise NotImplementedError()

    @overload
    def mirror(self, x: str, /) -> str:
        raise NotImplementedError()

    @overload
    def mirror(self, x: None, /) -> None:
        raise NotImplementedError()

    @overload
    def mirror_with_fallback(self, x: int, /) -> int:
        raise NotImplementedError()

    @overload
    def mirror_with_fallback(self, x: str, /) -> str:
        raise NotImplementedError()

    @overload
    def mirror_with_fallback(self, x: None, /) -> None:
        raise NotImplementedError()

    def mirror_with_fallback(self, x: Any, /) -> Any:
        raise NotImplementedError()


class IdentityImplementation:
    def mirror(self, x: Any) -> Any:
        return x

    def mirror_with_fallback(self, x: Any) -> Any:
        return x


class IdentityImplementationWithError:
    def mirror(self, x: Any) -> Any:
        if isinstance(x, int | float):
            return None
        return x

    def mirror_with_fallback(self, x: Any) -> Any:
        return self.mirror(x)


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (IdentityImplementation(), lambda i: i.mirror(0), 0),
        (IdentityImplementation(), lambda i: i.mirror("0"), "0"),
        (IdentityImplementation(), lambda i: i.mirror(None), None),
        (IdentityImplementation(), lambda i: i.mirror(55.5), 55.5),
        (IdentityImplementation(), lambda i: i.mirror(x=0), 0),
        (IdentityImplementationWithError(), lambda i: i.mirror(0), OverloadReturnTypeCheckingError),
        (IdentityImplementationWithError(), lambda i: i.mirror("0"), "0"),
        (
            IdentityImplementationWithError(),
            lambda i: i.mirror(0, 1),  # mypy: ignore[call-arg]
            TypeError,
        ),
        (IdentityImplementationWithError(), lambda i: i.mirror(None), None),
        (IdentityImplementationWithError(), lambda i: i.mirror(55.5), None),
        (IdentityImplementationWithError(), lambda i: i.mirror(x=0), None),
        (
            IdentityImplementationWithError(),
            lambda i: i.mirror_with_fallback(0),
            OverloadReturnTypeCheckingError,
        ),
        (IdentityImplementationWithError(), lambda i: i.mirror_with_fallback("0"), "0"),
        (
            IdentityImplementationWithError(),
            lambda i: i.mirror_with_fallback(0, 1),  # mypy: ignore[call-arg]
            TypeError,
        ),
        (IdentityImplementationWithError(), lambda i: i.mirror_with_fallback(None), None),
    ],
)
def test_overloaded_protocol[T](object: T, validation: Callable[[T], Any], expected: Any) -> None:
    validate_protocol(OverloadedProtocol, object, validation, expected)


class EmptyProtocol(Protocol): ...


@pt.mark.parametrize(
    "object, validation, expected",
    [
        ([], len, 0),
        pt.param(
            5,
            int.is_integer,
            True,
            marks=pt.mark.xfail(
                raises=TypeError, reason="`int.is_integer` uses a built-in descriptor."
            ),
        ),
        (5, lambda n: n.is_integer(), True),
        (None, lambda n: n is None, True),
        ("x", str, "x"),
        (callable_protocol_function, lambda f: f("name"), 4),
    ],
)
def test_empty_protocol[T](object: T, validation: Callable[[T], Any], expected: Any) -> None:
    validate_protocol(EmptyProtocol, object, validation, expected)


class ClassMethodProtocol(Protocol):
    @classmethod
    def class_method(cls, x: int) -> str:
        raise NotImplementedError()

    @classmethod
    @overload
    def overloaded_class_method(cls, x: int) -> int:
        raise NotImplementedError()

    @overload
    @classmethod
    def overloaded_class_method(cls, x: str) -> str:
        raise NotImplementedError()


class StaticMethodProtocol(Protocol):
    @staticmethod
    def static_method(x: str) -> int:
        raise NotImplementedError()

    @overload
    @staticmethod
    def overloaded_static_method(x: int) -> int:
        raise NotImplementedError()

    @staticmethod
    @overload
    def overloaded_static_method(x: str) -> str:
        raise NotImplementedError()


class ClassMethodAndStaticMethodProtocol(ClassMethodProtocol, StaticMethodProtocol, Protocol): ...


class OverloadImplementations:
    @staticmethod
    def overloaded_static_method(x: Any) -> str:
        return str(x)

    @classmethod
    def overloaded_class_method(cls, x: Any) -> str:
        return str(x)


class CorrectImplementation(OverloadImplementations):
    @classmethod
    def class_method(cls, x: int) -> str:
        return str(x)

    @staticmethod
    def static_method(x: str) -> int:
        return len(x)


class IncorrectImplementation(OverloadImplementations):
    @classmethod
    def class_method(cls, x: int) -> int:
        return x

    @staticmethod
    def static_method(x: str) -> str:
        return x


correct = CorrectImplementation()
incorrect = IncorrectImplementation()


@pt.mark.parametrize(
    "object, validation, expected",
    [
        (CorrectImplementation, lambda _: None, ProtocolIsInstanceCheckError),
        (IncorrectImplementation, lambda _: None, ProtocolIsInstanceCheckError),
        (correct, lambda c: c.overloaded_static_method("x"), "x"),
        (correct, lambda c: c.overloaded_class_method("x"), "x"),
        (correct, lambda c: c.class_method(12), "12"),
        (correct, lambda c: c.static_method("1"), 1),
        (incorrect, lambda ic: ic.class_method("12"), "12"),  # mypy: ignore[arg-type]
        (incorrect, lambda ic: ic.class_method(12), FunctionReturnTypeCheckingError),
        (incorrect, lambda ic: ic.static_method(1), 1),  # mypy: ignore[arg-type]
        (incorrect, lambda ic: ic.static_method("1"), FunctionReturnTypeCheckingError),
        (incorrect, lambda ic: ic.overloaded_static_method("x"), "x"),
        (incorrect, lambda ic: ic.overloaded_class_method("x"), "x"),
        (incorrect, lambda ic: ic.overloaded_static_method(12), OverloadReturnTypeCheckingError),
        (incorrect, lambda ic: ic.overloaded_class_method(12), OverloadReturnTypeCheckingError),
    ],
)
def test_descriptor_protocols[T](object: T, validation: Callable[[T], Any], expected: Any) -> None:
    validate_protocol(ClassMethodAndStaticMethodProtocol, object, validation, expected)


@pt.mark.typed
def test_clashing_protocols() -> None:
    class StringProtocol(Protocol):
        def method(self) -> str:
            raise NotImplementedError()

    class IntProtocol(Protocol):
        def method(self) -> int:
            raise NotImplementedError()

    class CombinedProtocol(StringProtocol, IntProtocol, Protocol): ...  # mypy: ignore[misc]  # ty: ignore[incompatible-method-override]

    class StringImplementer:
        def method(self) -> str:
            return "oops"

    class IntImplementer:
        def method(self) -> int:
            return 7

    validate_protocol(CombinedProtocol, StringImplementer(), lambda i: i.method(), "oops")
    validate_protocol(
        CombinedProtocol, IntImplementer(), lambda i: i.method(), FunctionReturnTypeCheckingError
    )


@pt.mark.parametrize(
    "protocol, object, validation, expected",
    [
        (Sized, [], len, 0),
        (Collection, {}, len, 0),
        (Sequence, [], len, ProtocolIsInstanceCheckError),
        (typing.Collection, {}, len, 0),
        (Collection, {}, lambda x: 0 in x, False),
    ],
)
@pt.mark.skip(reason="These don't have types because they're not from typeshed.")
def test_builtin_protocols[T](
    protocol: type, object: T, validation: Callable[[T], Any], expected: Any
) -> None:
    validate_protocol(protocol, object, validation, expected)


@pt.mark.typed
def test_protocol_is_not_protocol() -> None:
    assert ProtocolType.from_annotation(Protocol) is None


@pt.mark.typed
def test_instance_is_not_protocol() -> None:
    assert ProtocolType.from_annotation(NumberLetterInstanceImplementation) is None


@pt.mark.typed
def test_protocol_wrapping(subtests: pt.Subtests) -> None:
    raw = NumberLetterCorrectImplementation()
    typ = ProtocolType.from_annotation(RuntimeCheckableFlatProtocol)
    assert typ is not None
    wrapped = typ.wrap(raw)

    with subtests.test("equality"):
        assert raw is not wrapped
        assert raw == wrapped
        assert raw is wrapped.__wrapped__  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]

    with subtests.test("display"):
        assert str(wrapped) == str(raw)
        assert repr(wrapped) == repr(raw)

    with subtests.test("doc"):
        assert inspect.getdoc(wrapped) == inspect.getdoc(raw)

    with subtests.test("subtyping"):
        assert isinstance(wrapped, type(raw))

    with subtests.test("signature"):
        assert inspect.signature(wrapped) == inspect.signature(raw)

    with subtests.test("source"), pt.raises(TypeError):
        # Cannot get the source of an object.
        inspect.getsource(raw)

    with subtests.test("iteration"):
        with pt.raises(TypeError):
            iter(raw)  # mypy: ignore[call-overload]  # ty: ignore[no-matching-overload]
        with pt.raises(TypeError):
            iter(wrapped)  # mypy: ignore[call-overload]  # ty: ignore[no-matching-overload]
        iter(ProtocolType.from_annotation(EmptyProtocol).wrap([]))  # mypy: ignore[union-attr]  # ty: ignore[missing-union-attribute]
