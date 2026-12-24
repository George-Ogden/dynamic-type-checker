# ruff: file-ignore[non-pep604-annotation-union]
# ty: ignore[invalid-type-form,invalid-type-alias-type]
import sys
import typing
from typing import Any, Literal, TypeAliasType

from debug import pprint
from inline_snapshot import snapshot
import pytest as pt

from .errors.malformed_type import CyclicTypeError, MalformedTypeError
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
)
from .validate_type import validate_type


@pt.mark.parametrize(
    "typ, error_cls, error_msg",
    [
        (
            typing.Literal,
            MalformedTypeError,
            snapshot("typing.Literal is not a valid type. typing.Literal requires type arguments."),
        ),
        (
            typing.Literal[int],
            MalformedTypeError,
            snapshot(
                "typing.Literal[int] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.Literal[a_function],
            MalformedTypeError,
            snapshot(
                "typing.Literal[a_function] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.Union,
            MalformedTypeError,
            snapshot("typing.Union is not a valid type. typing.Union requires type arguments."),
        ),
        (
            typing.Union[bool, typing.Literal[int]],
            MalformedTypeError,
            snapshot(
                "typing.Union[bool, typing.Literal[int]] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            bool | typing.Literal[float],
            MalformedTypeError,
            snapshot(
                "typing.Union[bool, typing.Literal[float]] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal[float]),
            MalformedTypeError,
            snapshot(
                "BrokenTypeAlias is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal[float]) | None,
            MalformedTypeError,
            snapshot(
                "BrokenTypeAlias | None is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.TypeAliasType("BrokenTypeAlias", typing.Literal) | None,
            MalformedTypeError,
            snapshot(
                "BrokenTypeAlias | None is not a valid type. typing.Literal requires type arguments."
            ),
        ),
        (
            Literal[InvalidLiteral],
            MalformedTypeError,
            snapshot(
                "typing.Literal[InvalidLiteral] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            Literal[TypeAliasType("TypeAliasToClass", OneFieldClass)],
            MalformedTypeError,
            snapshot(
                "typing.Literal[TypeAliasToClass] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            typing.Literal[ZeroOrOneUnion],
            MalformedTypeError,
            snapshot(
                "typing.Literal[ZeroOrOneUnion] is not a valid type. typing.Literal types may only contain primitive values, enum values, nested literals or aliases to literal types."
            ),
        ),
        (
            RecursiveTypeAlias,
            CyclicTypeError,
            snapshot(
                "RecursiveTypeAlias is not a valid type. The type alias RecursiveTypeAlias is defined in terms of itself."
            ),
        ),
        (
            MutuallyRecursiveTypeAlias1,
            CyclicTypeError,
            snapshot(
                "MutuallyRecursiveTypeAlias1 is not a valid type. The types MutuallyRecursiveTypeAlias1 and MutuallyRecursiveTypeAlias2 are defined in terms of each other."
            ),
        ),
        (
            BigMutuallyRecursiveTypeAlias3 | None,
            CyclicTypeError,
            snapshot(
                "BigMutuallyRecursiveTypeAlias3 | None is not a valid type. The types BigMutuallyRecursiveTypeAlias3, BigMutuallyRecursiveTypeAlias1 and BigMutuallyRecursiveTypeAlias2 are defined in terms of each other."
            ),
        ),
        (
            RecursiveUnionType,
            CyclicTypeError,
            snapshot(
                "RecursiveUnionType is not a valid type. The type alias RecursiveUnionType is defined in terms of itself."
            ),
        ),
        (
            RecursiveLiteralType,
            CyclicTypeError,
            snapshot(
                "RecursiveLiteralType is not a valid type. The type alias RecursiveLiteralType is defined in terms of itself."
            ),
        ),
    ],
)
def test_validate_type(typ: Any, error_cls: type[Exception], error_msg: str) -> None:
    pprint(typ, prefix="typ = ", file=sys.stderr)
    with pt.raises(error_cls) as e:
        validate_type(typ)
    assert str(e.value) == error_msg
    assert type(e.value) is error_cls
