# ruff: file-ignore[non-pep585-annotation,non-pep604-annotation-union]
# ty: ignore[invalid-type-form,invalid-type-alias-type,invalid-legacy-type-variable]
import contextlib
import sys
import types
import typing
from typing import Any, Literal, TypeAliasType, TypeVar

from debug import pprint
from inline_snapshot import snapshot
import pytest as pt
import typing_extensions

from .errors.cyclic_type import CyclicTypeError
from .errors.malformed_type import (
    ExplicitlyDisallowedTypeError,
    InvalidLiteralValueError,
    MalformedTypeError,
    MissingTypeArgumentsError,
)
from .errors.nested import _NestedError
from .errors.unknown import UnknownTypeError
from .test_utils import (
    BigMutuallyRecursiveTypeAlias3,
    InvalidLiteral,
    InvalidTuple,
    InvalidTypingExtensionsAlias,
    MutuallyRecursiveTypeAlias1,
    OneFieldClass,
    RecursiveLiteralType,
    RecursiveTuple,
    RecursiveTypeAlias,
    RecursiveUnionType,
    ZeroOrOneUnion,
    a_function,
    replace_id,
)
from .validate_type import validate_type


@pt.mark.parametrize(
    "typ, error_cls, error_msg",
    [
        # Literal types
        (
            typing.Literal,
            MissingTypeArgumentsError,
            snapshot("`Literal` is not a valid type. `Literal` requires type arguments."),
        ),
        (
            typing.Literal[int],
            InvalidLiteralValueError,
            snapshot(
                "`Literal[int]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'int'>`.)"
            ),
        ),
        (
            typing.Literal[a_function],
            InvalidLiteralValueError,
            snapshot(
                "`Literal[a_function]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<function a_function at [ID]>`.)"
            ),
        ),
        # Union types
        (
            typing.Union,
            MissingTypeArgumentsError,
            snapshot("`Union` is not a valid type. `Union` requires type arguments."),
        ),
        (
            typing.Union[bool, typing.Literal[int]],
            InvalidLiteralValueError,
            snapshot(
                "`Union[bool, Literal[int]]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'int'>`.)"
            ),
        ),
        (
            bool | typing.Literal[float],
            InvalidLiteralValueError,
            snapshot(
                "`Union[bool, Literal[float]]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'float'>`.)"
            ),
        ),
        # Type aliases
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal[float]),
            InvalidLiteralValueError,
            snapshot(
                "`BrokenTypeAlias` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'float'>`.)"
            ),
        ),
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal[float]) | None,
            InvalidLiteralValueError,
            snapshot(
                "`BrokenTypeAlias | None` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'float'>`.)"
            ),
        ),
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal) | None,
            MissingTypeArgumentsError,
            snapshot(
                "`BrokenTypeAlias | None` is not a valid type. `Literal` requires type arguments."
            ),
        ),
        (
            Literal[InvalidLiteral],
            InvalidLiteralValueError,
            snapshot(
                "`Literal[InvalidLiteral]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `typing.Literal`.)"
            ),
        ),
        (
            Literal[TypeAliasType("TypeAliasToClass", OneFieldClass)],
            InvalidLiteralValueError,
            snapshot(
                "`Literal[TypeAliasToClass]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `<class 'dynamic_type_checker.test_utils.OneFieldClass'>`.)"
            ),
        ),
        (
            typing.Literal[ZeroOrOneUnion],
            InvalidLiteralValueError,
            snapshot(
                "`Literal[ZeroOrOneUnion]` is not a valid type. `Literal` types may only contain primitive values, enum values, nested literals or aliases to literal types (got `Zero | One`.)"
            ),
        ),
        # Recursive types
        (
            RecursiveTypeAlias,
            CyclicTypeError,
            snapshot(
                "`RecursiveTypeAlias` is not a valid type. The type alias `RecursiveTypeAlias` is defined in terms of itself."
            ),
        ),
        (
            MutuallyRecursiveTypeAlias1,
            CyclicTypeError,
            snapshot(
                "`MutuallyRecursiveTypeAlias1` is not a valid type. The types `MutuallyRecursiveTypeAlias1` and `MutuallyRecursiveTypeAlias2` are defined in terms of each other."
            ),
        ),
        (
            BigMutuallyRecursiveTypeAlias3 | None,
            CyclicTypeError,
            snapshot(
                "`BigMutuallyRecursiveTypeAlias3 | None` is not a valid type. The types `BigMutuallyRecursiveTypeAlias3`, `BigMutuallyRecursiveTypeAlias1` and `BigMutuallyRecursiveTypeAlias2` are defined in terms of each other."
            ),
        ),
        (
            RecursiveUnionType,
            CyclicTypeError,
            snapshot(
                "`RecursiveUnionType` is not a valid type. The type alias `RecursiveUnionType` is defined in terms of itself."
            ),
        ),
        (
            RecursiveLiteralType,
            CyclicTypeError,
            snapshot(
                "`RecursiveLiteralType` is not a valid type. The type alias `RecursiveLiteralType` is defined in terms of itself."
            ),
        ),
        (
            RecursiveTuple,
            CyclicTypeError,
            snapshot(
                "`RecursiveTuple` is not a valid type. The type alias `RecursiveTuple` is defined in terms of itself."
            ),
        ),
        (
            InvalidTuple,
            CyclicTypeError,
            snapshot(
                "`InvalidTuple` is not a valid type. The type alias `RecursiveTypeAlias` is defined in terms of itself."
            ),
        ),
        (
            tuple[RecursiveUnionType],
            CyclicTypeError,
            snapshot(
                "`tuple[RecursiveUnionType]` is not a valid type. The type alias `RecursiveUnionType` is defined in terms of itself."
            ),
        ),
        (
            InvalidTypingExtensionsAlias,
            CyclicTypeError,
            snapshot(
                "`InvalidTypingExtensionsAlias` is not a valid type. The type alias `RecursiveTypeAlias` is defined in terms of itself."
            ),
        ),
        # Allowed types
        (type, None, ""),
        (types.FunctionType, None, ""),
        (typing.Self, None, ""),
        (typing_extensions.sentinel, None, ""),
        (typing_extensions.sentinel("_MISSING"), None, ""),
        ("string annotation", None, ""),
        (typing.LiteralString, None, ""),
        (typing.TypeVar("T"), None, ""),
        (typing.ParamSpec("P"), None, ""),  # ty: ignore[invalid-paramspec]
        (type | None, None, ""),
        (tuple, None, ""),
        (typing.ForwardRef("CustomTypeHint"), None, ""),
        # Disallowed types
        ((), ExplicitlyDisallowedTypeError, snapshot("`()` is not a valid type.")),
        (
            (int, str),
            ExplicitlyDisallowedTypeError,
            snapshot("`(<class 'int'>, <class 'str'>)` is not a valid type."),
        ),
        (
            typing.get_args,
            ExplicitlyDisallowedTypeError,
            snapshot("`<function get_args at [ID]>` is not a valid type."),
        ),
        (
            typing.TYPE_CHECKING,
            ExplicitlyDisallowedTypeError,
            snapshot("`False` is not a valid type."),
        ),
        (..., ExplicitlyDisallowedTypeError, snapshot("`...` is not a valid type.")),
        ({"set"}, ExplicitlyDisallowedTypeError, snapshot("`{'set'}` is not a valid type.")),
        (
            lambda: None,
            ExplicitlyDisallowedTypeError,
            snapshot("`<function <lambda> at [ID]>` is not a valid type."),
        ),
        (
            typing_extensions.get_annotations,
            ExplicitlyDisallowedTypeError,
            snapshot("`<function get_annotations at [ID]>` is not a valid type."),
        ),
        (
            typing.Union[..., int],
            ExplicitlyDisallowedTypeError,
            snapshot("`Union[..., int]` is not a valid type. `...` is not a valid type."),
        ),
        # Tuple types
        (
            tuple[..., ..., ...],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[..., ..., ...]` is not a valid type. `...` is not a valid type."),
        ),
        (
            tuple[(), (), ()],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[(), (), ()]` is not a valid type. `()` is not a valid type."),
        ),
        (
            tuple[..., ...],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[..., ...]` is not a valid type. `...` is not a valid type."),
        ),
        (
            tuple[(), ...],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[(), ...]` is not a valid type. `()` is not a valid type."),
        ),
        (
            tuple[int, int, ...],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[int, int, ...]` is not a valid type. `...` is not a valid type."),
        ),
        (
            tuple[int, ..., int],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot("`tuple[int, ..., int]` is not a valid type. `...` is not a valid type."),
        ),
        (
            tuple[tuple[tuple[...], ...], ...],  # mypy: ignore[misc]
            ExplicitlyDisallowedTypeError,
            snapshot(
                "`tuple[tuple[tuple[...], ...], ...]` is not a valid type. `...` is not a valid type."
            ),
        ),
        (
            typing.Tuple[..., ...],
            ExplicitlyDisallowedTypeError,
            snapshot("`Tuple[..., ...]` is not a valid type. `...` is not a valid type."),
        ),
        # Unknown
        (
            tuple[*typing.TypeVarTuple("Ts")],  # mypy: ignore[misc]
            UnknownTypeError,
            snapshot("Unknown type `tuple[typing.Unpack[Ts]]`. Unknown type `Unpack[Ts]`."),
        ),
        (
            tuple[typing.Unpack[typing.TypeVarTuple("Ts")]],  # mypy: ignore[misc]
            UnknownTypeError,
            snapshot("Unknown type `tuple[typing.Unpack[Ts]]`. Unknown type `Unpack[Ts]`."),
        ),
        (
            typing.ParamSpec("P"),  # ty: ignore[invalid-paramspec]
            UnknownTypeError,
            snapshot("Unknown type `~P`."),
        ),
        (
            typing.ParamSpecArgs(typing.ParamSpec("P")),  # ty: ignore[invalid-paramspec]
            UnknownTypeError,
            snapshot("Unknown type `P.args`."),
        ),
        (
            typing.ParamSpecKwargs(typing.ParamSpec("P")),  # ty: ignore[invalid-paramspec]
            UnknownTypeError,
            snapshot("Unknown type `P.kwargs`."),
        ),
        (typing.TypeVarTuple("Ts"), UnknownTypeError, snapshot("Unknown type `Ts`.")),
        (
            typing.Unpack[typing.TypeVarTuple("Ts")],
            UnknownTypeError,
            snapshot("Unknown type `Unpack[Ts]`."),
        ),
        (
            typing.Concatenate[
                typing.ParamSpec("P"), typing.ParamSpec("Q")  # ty: ignore[invalid-paramspec]
            ],
            UnknownTypeError,
            snapshot("Unknown type `Concatenate[~P, ~Q]`."),
        ),
    ],
)
def test_validate_type(typ: Any, error_cls: type[Exception] | None, error_msg: str) -> None:
    pprint(typ, prefix="typ = ", file=sys.stderr)
    if error_cls is None:
        with contextlib.suppress(UnknownTypeError):
            validate_type(typ)
    else:
        with pt.raises((MalformedTypeError, UnknownTypeError)) as e:
            validate_type(typ)
        assert replace_id(str(e.value)) == error_msg
        if isinstance(e.value, _NestedError):
            assert type(e.value.error) is error_cls
        else:
            assert type(e.value) is error_cls


@pt.mark.typed
def test_invalid_type_vars(subtests: pt.Subtests) -> None:
    with subtests.test("bivariance"), pt.raises(ValueError):
        T = TypeVar("T", contravariant=True, covariant=True)  # mypy: ignore[misc]  # ruff: ignore[type-bivariance,unused-variable]

    with subtests.test("covariant and infer variance"), pt.raises(ValueError):
        X = TypeVar("X", infer_variance=True, covariant=True)  # mypy: ignore[misc]  # ruff: ignore[type-name-incorrect-variance,unused-variable]

    with subtests.test("contravariant and infer variance"), pt.raises(ValueError):
        Y = TypeVar("Y", infer_variance=True, contravariant=True)  # mypy: ignore[misc]  # ruff: ignore[type-name-incorrect-variance,unused-variable]

    with subtests.test("one constraint"), pt.raises(TypeError):
        U = TypeVar("U", int)  # mypy: ignore[misc]  # ruff: ignore[unused-variable]  # ty: ignore[invalid-type-variable-constraints]

    with subtests.test("constraints and bounds"), pt.raises(TypeError):
        R = TypeVar("R", int, str, bound=object)  # mypy: ignore[misc]  # ruff: ignore[unused-variable]
