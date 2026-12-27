# ruff: file-ignore[non-pep604-annotation-union]
# ty: ignore[invalid-type-form,invalid-type-alias-type]
import sys
import typing
from typing import Any, Literal, TypeAliasType

from debug import pprint
from inline_snapshot import snapshot
import pytest as pt

from .errors.malformed_type import (
    CyclicTypeError,
    InvalidLiteralValueError,
    MalformedTypeError,
    MissingTypeArgumentsError,
    NestedMalformedTypeError,
)
from .test_utils import (
    BigMutuallyRecursiveTypeAlias3,
    InvalidLiteral,
    MutuallyRecursiveTypeAlias1,
    OneFieldClass,
    RecursiveLiteralType,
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
    ],
)
def test_validate_type(typ: Any, error_cls: type[Exception], error_msg: str) -> None:
    pprint(typ, prefix="typ = ", file=sys.stderr)
    with pt.raises(MalformedTypeError) as e:
        validate_type(typ)
    assert replace_id(str(e.value)) == error_msg
    if isinstance(e.value, NestedMalformedTypeError):
        assert type(e.value.error) is error_cls
    else:
        assert type(e.value) is error_cls
