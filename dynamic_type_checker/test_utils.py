# ruff: file-ignore[non-pep695-type-alias]
# mypy: disable-error-code="misc,valid-type"
# ty: ignore[invalid-type-form,cyclic-type-alias-definition]
from collections.abc import Sized
import enum
import re
import typing
from typing import (
    Any,
    Literal,
    LiteralString,
    NoReturn,
    Protocol,
    TypeAlias,
    TypeAliasType,
    overload,
    runtime_checkable,
)

import typing_extensions


class EmptyClass: ...


class OneFieldClass:  # ruff: ignore[class-as-data-structure]
    def __init__(self, x: Any) -> None:
        self.x = x


class MetaclassIsInstance(type):
    def __instancecheck__(cls, instance: object) -> bool:
        return cls.is_instance(instance)

    @classmethod
    def is_instance(cls, x: object) -> bool:
        return issubclass(type(x), cls)


class CustomMetaclassIsInstance(metaclass=MetaclassIsInstance):
    @classmethod
    def is_instance(cls, x: object) -> bool:
        return isinstance(x, int) and x > 0


class CustomMetaclassSubclassIsInstance(CustomMetaclassIsInstance): ...


class EqualityError:
    def __eq__(self, other: object) -> bool:
        raise NotImplementedError()


Bull = enum.IntEnum("Bull", [("Twoo", 1), ("Faws", 0)])
Colors = enum.Enum("Colors", ["RED", "GREEN", "BLUE"])
Rotations = enum.Flag("Rotations", ["ROT90", "ROT180"])


def replace_id(s: str, /, replacement: str = "[ID]") -> str:
    """Replace any Python hex ids with the replacement."""
    return re.sub(r"\b0x[0-9a-f]{12}\b", replacement, s)


def format_error(s: Exception) -> str:
    """Replace any Python hex ids with the replacement."""
    return replace_id(str(s)).replace("\n", "↩ ")


def a_function(a: int) -> int:
    return a


def no_argument_function() -> None: ...


def positional_only_arg_fn(x: int, /) -> int:
    return x + 1


def positional_keyword_arg_fn(x: int, y: int) -> int:
    return x**y


def keyword_arg_fn(*, seq: tuple, idx: int) -> float:
    return seq[idx]


def type_error_function(*args: int) -> NoReturn:
    raise TypeError()


def variadic_arg_function(*args: bool) -> tuple:
    return args


def variadic_kwarg_function(**kwargs: str) -> dict:
    return kwargs


def fully_mixed_function(
    pos_one: str, pos_two: str, /, mixed: int, *args: bool, keyword: float, **kwargs: tuple
) -> tuple:
    return pos_one, pos_two, mixed, *args, keyword, *kwargs.values()


def partially_typed_arguments_function(a: int, b, c: str, d) -> str:  # mypy: ignore[no-untyped-def]  # ruff: ignore[unannotated-parameter]
    return "abcd"


def untyped_arguments_function(x, *, y, z) -> int:  # mypy: ignore[no-untyped-def]  # ruff: ignore[unannotated-parameter]
    return 123


def untyped_return_function(x: int):  # mypy: ignore[no-untyped-def]  # ruff: ignore[missing-return-annotation-for-public-function]
    return x


def wrong_return_type_function() -> str:
    return 4  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


def invalid_return_type_function_with_args(x: int) -> bool:
    return x  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


def incorrect_default_argument_function(x: int = "str") -> int:  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
    return x


def incorrect_default_arguments_function(  # mypy: ignore[no-untyped-def]
    x="str",  # ruff: ignore[unannotated-parameter]
    /,
    y: int = 3.5,  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
    *,
    z: bool = None,  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]  # ruff: ignore[implicit-optional]
) -> int:
    return 7


@overload
def binary_overloaded_function(x: Literal[True], y: bool) -> Literal[False]: ...


@overload
def binary_overloaded_function(x: Literal[False], y: bool) -> Literal[True]: ...


def binary_overloaded_function(x: bool, y: bool) -> bool:
    return y


@overload
def widening_overloaded_function() -> Literal[0]: ...


@overload
def widening_overloaded_function(x: Any) -> int: ...  # ty: ignore[inconsistent-overload-implementation]


@overload
def widening_overloaded_function(x: Any, y: Any) -> int: ...  # ty: ignore[inconsistent-overload-implementation]


def widening_overloaded_function(*args: Any) -> int | float:
    return sum(args, start=1)


@overload
def overloaded_function_with_incorrect_default_argument(
    x: bool,
    y: Literal[False] = 0.0,  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
) -> float: ...


@overload
def overloaded_function_with_incorrect_default_argument(x: bool, y: bool = False) -> Any: ...


@overload
def overloaded_function_with_incorrect_default_argument(
    x: bool,
    y: Literal[False] = 0.0,  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
) -> float: ...


def overloaded_function_with_incorrect_default_argument(x: bool, y: bool = False) -> Any:
    return y


@overload
def overloaded_function_with_multiple_incorrect_default_arguments(x: int = 7) -> int: ...


@overload
def overloaded_function_with_multiple_incorrect_default_arguments(
    y: float = 7.5j,  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
) -> float: ...


@overload
def overloaded_function_with_multiple_incorrect_default_arguments(
    z: None = (),  # mypy: ignore[assignment]  # ty: ignore[invalid-parameter-default]
) -> None: ...


def overloaded_function_with_multiple_incorrect_default_arguments(
    *args: Any, **kwargs: Any
) -> float | None:
    return [*args, *kwargs.values()][0]


@overload
def one_overload_function(x: int) -> int: ...  # ty: ignore[single-overload]
def one_overload_function(x: int | float) -> int | float:
    return x


@overload
def partially_typed_overloaded_function(x) -> Literal[0]: ...  # mypy: ignore[no-untyped-def]  # ruff: ignore[unannotated-parameter]
@overload
def partially_typed_overloaded_function(x: int, y: bool = False) -> Literal[1]: ...
def partially_typed_overloaded_function(x: Any, y: bool = False) -> int:
    return x


def unknown_return_type_function() -> LiteralString:
    return ""


def unknown_argument_type_function(_: LiteralString, /) -> str:
    return ""


def misused_string_or_bytes[B: (str, bytes)](x: B, y: B) -> B:
    return str(x) + str(y)  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


def none_bound[N: None](x: N) -> N:
    return x


def no_constraints[T: ()](x: T) -> T:  # ty: ignore[invalid-type-variable-constraints]
    return x


def single_constraint[T: (int,)](x: T) -> T:  # ty: ignore[invalid-type-variable-constraints]
    return x


def tuple_bound[T: type](x: tuple[T, T, Any], /) -> T:
    return x[2]


def self_bounded[T: T](x: T, /) -> T:  # mypy: ignore[name-defined]  # ty: ignore[invalid-type-variable-bound]
    return x


def double_bounded[T: U, U: T](x: tuple[T, U], /) -> T:  # mypy: ignore[name-defined]# ty: ignore[invalid-type-variable-bound]
    return x[0]


class ScopedTypeVariables[T: int]:
    def foo[U](self, x: U) -> T:
        return x  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]

    def bar[**P](self, f: P) -> T:
        raise NotImplementedError()


class CallableClass:
    def __call__(self, x: int) -> int:
        return x


class NamedNumber(typing.NamedTuple):
    name: str
    number: float


class DuckTuple(tuple[Literal["duck"], ...]):
    def __init__(self) -> None:
        super().__init__()

    def __len__(self) -> Literal[4]:
        return 4

    def __getitem__(self, idx: Any, /) -> Any:
        return "duck"


class LyingTuple(tuple[object, ...]):
    def __len__(self) -> int:
        return super().__len__() + 1


@runtime_checkable
class NumberLetterProtocol(Protocol):
    def number(self) -> int:
        raise NotImplementedError()

    def letter(self) -> str:
        raise NotImplementedError()


class NumberLetterCorrectSubclass(NumberLetterProtocol):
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


class CallableProtocol(Protocol):
    def __call__(self, name: str) -> int:
        raise NotImplementedError()


def callable_protocol_function(name: Sized) -> int:
    return len(name)


def not_callable_protocol_function(name: Sized) -> float:
    return len(name) + 0.0


class EmptyProtocol(Protocol): ...


type IntAlias = int
type UnionAlias = int | str | OneFieldClass
type IntAliasAlias = IntAlias
ClassAlias: TypeAlias = OneFieldClass
AClassAlias = TypeAliasType("AClassAlias", OneFieldClass)

type Zero = Literal[False, 0]
type One = Literal[True, 1]
type ZeroOrOneLiteral = Literal[Zero, One]
type ZeroOrOneUnion = Zero | One

type InvalidLiteral = Literal

type RecursiveTypeAlias = RecursiveTypeAlias
type MutuallyRecursiveTypeAlias1 = MutuallyRecursiveTypeAlias2
type MutuallyRecursiveTypeAlias2 = MutuallyRecursiveTypeAlias1
type BigMutuallyRecursiveTypeAlias1 = BigMutuallyRecursiveTypeAlias2
type BigMutuallyRecursiveTypeAlias2 = BigMutuallyRecursiveTypeAlias3
type BigMutuallyRecursiveTypeAlias3 = BigMutuallyRecursiveTypeAlias1
type RecursiveUnionType = RecursiveUnionType | int
type RecursiveLiteralType = Literal[RecursiveLiteralType]
type DiamondType = IntAlias | IntAliasAlias

ValidTypingExtensionsAlias = typing_extensions.TypeAliasType("ValidTypingExtensionsAlias", int)
InvalidTypingExtensionsAlias = typing_extensions.TypeAliasType(
    "InvalidTypingExtensionsAlias", RecursiveTypeAlias
)

type RecursiveTuple = tuple[int, RecursiveTuple | None]
type InvalidTuple = tuple[int, RecursiveTypeAlias]


type IdentityIntAlias[T: int] = T
type PairString[T: (str, bytes), U: str] = tuple[T, U]
