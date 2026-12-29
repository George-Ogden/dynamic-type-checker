# ruff: file-ignore[non-pep585-annotation,non-pep604-annotation-union,redundant-bool-literal,unnecessary-literal-union]
# ty: ignore[invalid-type-form,invalid-legacy-type-variable]
from collections import namedtuple
import math
import sys
import types
import typing
from unittest import mock

from debug import pprint
import pytest as pt
import typing_extensions
from typing_extensions import TypeForm

from .check_type import check_type
from .config import CONFIG, UnknownTypeBehavior
from .errors.unknown import NestedUnknownTypeError
from .future_annotations_test_utils import RecursiveNamedTuple
from .test_utils import (
    AClassAlias,
    Bull,
    Colors,
    CustomMetaclassIsInstance,
    CustomMetaclassSubclassIsInstance,
    DiamondType,
    DuckTuple,
    EmptyClass,
    EqualityError,
    IdentityIntAlias,
    IntAlias,
    IntAliasAlias,
    LyingTuple,
    NamedNumber,
    One,
    OneFieldClass,
    PairString,
    Rotations,
    UnionAlias,
    ValidTypingExtensionsAlias,
    Zero,
    ZeroOrOneLiteral,
    ZeroOrOneUnion,
)
from .utils import TypeAnnotation


@pt.mark.parametrize(
    "typ, obj, succeeds",
    [
        # primitive types
        (bool, True, True),
        (bool, 5, False),
        (bool, None, False),
        (int, 6, True),
        (int, True, True),
        (int, 7.4, False),
        (int, "hello", False),
        (int, None, False),
        (str, "hello", True),
        (str, 7, False),
        (str, 7.4, False),
        (str, True, False),
        (float, 96.3, True),
        (float, True, False),
        (float, 9, False),
        (float, "True", False),
        (list, ["True"], True),
        (list, True, False),
        (list, "True", False),
        (tuple, (), True),
        (tuple, ((),), True),
        (tuple, (3), False),
        (tuple, [2], False),
        (tuple, None, False),
        # classes
        (EmptyClass, EmptyClass(), True),
        (EmptyClass, EmptyClass, False),
        (EmptyClass, 5, False),
        (EmptyClass, OneFieldClass("no"), False),
        (OneFieldClass, OneFieldClass("no"), True),
        (OneFieldClass, OneFieldClass(10), True),
        (OneFieldClass, OneFieldClass, False),
        (OneFieldClass, None, False),
        # custom metaclasses
        pt.param(
            CustomMetaclassIsInstance,
            CustomMetaclassIsInstance(),
            False,
            marks=pt.mark.xfail,  # see https://github.com/python/cpython/issues/144873
        ),
        (CustomMetaclassIsInstance, CustomMetaclassSubclassIsInstance(), False),
        (CustomMetaclassSubclassIsInstance, 2, True),
        (CustomMetaclassIsInstance, 5, True),
        (CustomMetaclassIsInstance, 1, True),
        (CustomMetaclassIsInstance, 0, False),
        (CustomMetaclassIsInstance, -5, False),
        (CustomMetaclassIsInstance, 1.0, False),
        (CustomMetaclassIsInstance, True, True),
        (CustomMetaclassIsInstance, False, False),
        # None type hint
        (None, None, True),
        (None, 1, False),
        (None, (), False),
        (types.NoneType, None, True),
        (types.NoneType, 3.1, False),
        # Any type hint
        (typing.Any, 1, True),
        (typing.Any, None, True),
        (typing.Any, OneFieldClass(1), True),
        (typing.Any, OneFieldClass, True),
        # Never/NoReturn type hint
        (typing.Never, 1, False),
        (typing.Never, object, False),
        (typing.NoReturn, 1, False),
        (typing.NoReturn, RuntimeError(), False),
        # Literal type hint
        (typing.Literal[2], 2, True),
        (typing.Literal[2], 3, False),
        (typing.Literal[1, 2], 3, False),
        (typing.Literal[1, 3], 3, True),
        (typing.Literal[True], 1, False),
        (typing.Literal[False], 0, False),
        (typing.Literal[False], False, True),
        (typing.Literal[False], True, False),
        (TypeForm(typing.Literal["abcd"]), True, False),
        (TypeForm(typing.Literal["abcd", "ef"]), "e", False),
        (TypeForm(typing.Literal["abcd", "ef"]), "abcd", True),
        (TypeForm(typing.Literal["abcd", "ef"]), "ef", True),
        (typing.Literal[Bull.Twoo], Bull.Twoo, True),
        (typing.Literal[Bull.Twoo], Bull.Faws, False),
        (typing.Literal[1], Bull.Twoo, False),
        (typing.Literal[Bull.Twoo], 1, False),
        (typing.Literal[Bull.Twoo], 0, False),
        (typing.Literal[Bull.Twoo], True, False),
        (typing.Literal[Bull.Twoo], False, False),
        (typing.Literal[Colors.BLUE], Colors.BLUE, True),
        (typing.Literal[Colors.BLUE], Colors.RED, False),
        (typing.Literal[Colors.BLUE], 2, False),
        (typing.Literal[Colors.BLUE], "BLUE", False),
        (typing.Literal[Colors.BLUE], "RED", False),
        (typing.Literal[Rotations.ROT90], Rotations.ROT90, True),
        (typing.Literal[Rotations.ROT90], Rotations.ROT180, False),
        (typing.Literal[Rotations.ROT90], Rotations.ROT90 | Rotations.ROT180, False),
        (typing.Literal[Rotations.ROT90], Rotations.ROT90 | Rotations.ROT90, True),
        (
            typing.Literal[Rotations.ROT90 | Rotations.ROT180],
            Rotations.ROT180 | Rotations.ROT90,
            True,
        ),
        (typing.Literal[Rotations.ROT90 | Rotations.ROT180], Rotations.ROT90, False),
        (typing.Literal[Rotations.ROT90, Rotations.ROT180], Rotations.ROT90, True),
        (typing.Literal[Rotations.ROT90], 1, False),
        (typing.Literal[Rotations.ROT180], 2, False),
        (typing.Literal[Rotations(0)], Rotations(0), True),
        (typing.Literal[Rotations(0)], Rotations(1), False),
        (typing.Literal[None], None, True),  # ruff: ignore[redundant-none-literal]
        (typing.Literal[None], 1, False),  # ruff: ignore[redundant-none-literal]
        (typing.Literal[b"1234"], b"1234", True),
        (typing.Literal[b"1234"], "1234", False),
        (typing.Literal[b"1234"], int.from_bytes(b"1234"), False),
        (typing.Literal[b"1234"], 1234, False),
        (typing.Literal[1, 2, 3], EqualityError(), False),
        # union types
        (typing.Union[int, str], 5, True),
        (typing.Union[int, str], "5", True),
        (typing.Union[int, str], b"5", False),
        (typing.Union[int], 5, True),
        (typing.Union[int], "", False),
        (typing.Union[typing.Union[int, str], typing.Union[bool, None]], b"", False),
        (typing.Union[typing.Union[int, str], typing.Union[bool, None]], None, True),
        (typing.Union[typing.Literal[0, 1], typing.Literal[True, False]], True, True),
        (typing.Union[typing.Literal[0, 1], typing.Literal[True, False]], 2, False),
        (int | str, 5, True),
        (int | str, "5", True),
        (int | str, b"5", False),
        (typing.Union[int, str] | typing.Union[bool, None], b"", False),
        (typing.Union[int, str] | typing.Union[bool, None], None, True),
        (typing.Literal[0, 1] | typing.Literal[True, False], True, True),
        (typing.Literal[0, 1] | typing.Literal[True, False], 2, False),
        (IntAlias, 10, True),
        (IntAlias, 10.3, False),
        (UnionAlias, OneFieldClass(3), True),
        (UnionAlias, 3, True),
        (UnionAlias, None, False),
        (IntAlias, IntAlias, False),
        (IntAliasAlias, 3, True),
        (IntAliasAlias, IntAlias, False),
        (IntAliasAlias, "3", False),
        (AClassAlias, OneFieldClass("bob"), True),
        (AClassAlias, OneFieldClass, False),
        (AClassAlias, "bob", False),
        (ZeroOrOneUnion, True, True),
        (typing.Literal[Zero, One], 0, True),
        (ZeroOrOneUnion, 0, True),
        (ZeroOrOneLiteral, 1, True),
        (ZeroOrOneLiteral, False, True),
        (ZeroOrOneLiteral, 2, False),
        (ZeroOrOneUnion, 2, False),
        (DiamondType, 3, True),
        (DiamondType, "hi", False),
        (ValidTypingExtensionsAlias, 100, True),
        (ValidTypingExtensionsAlias, "hi", False),
        # tuple types
        (tuple[()], (), True),
        (tuple[()], ((),), False),
        (tuple[int], (1,), True),
        (tuple[int], (1, 2), False),
        (tuple[int, str], (1, "2"), True),
        (tuple[int, str], ("2", 1), False),
        (tuple[int, str], (2, 1), False),
        (tuple[int, str], ("2", "1"), False),
        (tuple[tuple[()], int | None, tuple[()]], ((), None, ()), True),
        (tuple[tuple[()], int | None, tuple[()]], ((), 1, ()), True),
        (tuple[tuple[()], int | None, tuple[()]], (None, 1, ()), False),
        (typing.Tuple[typing.Literal[0], typing.Literal[1]], (0, 1), True),
        (typing.Tuple[typing.Literal[0], typing.Literal[1]], (1, 0), False),
        (tuple[typing.Literal[0], typing.Literal[1]], [0, 1], False),
        (tuple[int, int, int], {0, 1, 2}, False),
        (tuple[int, ...], (0, 1, 2), True),
        (tuple[int, ...], (0,), True),
        (tuple[int, ...], (), True),
        (typing.Tuple[int, ...], (0,), True),
        (typing.Tuple[int, ...], (None,), False),
        (tuple[int, ...], (0, 1, 2, 3.0), False),
        (tuple[int, ...], {0, 1, 2}, False),
        (tuple[tuple[str, ...], ...], ((), ("1",), ("2", "3")), True),
        (tuple[tuple[str, ...], ...], ((), ("1",), "2"), False),
        (
            tuple,
            namedtuple("Thing", ["number", "letter"])(1, "2"),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            True,
        ),
        (
            tuple[int, str],
            namedtuple("Thing", ["number", "letter"])(1, "2"),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            True,
        ),
        (
            tuple[int, str, int],
            namedtuple("Thing", ["number", "letter"])(1, "2"),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            False,
        ),
        (
            tuple[str, int],
            namedtuple("Thing", ["number", "letter"])(1, "2"),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            False,
        ),
        (
            tuple[int, int],
            namedtuple("Point", ["x", "y"])(1, 2),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            True,
        ),
        (
            tuple[int, ...],
            namedtuple("Point", ["x", "y"])(1, 2),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            True,
        ),
        (
            tuple[int, int, int],
            namedtuple("Point", ["x", "y"])(1, 2),  # mypy: ignore[arg-type,call-arg]  # ruff: ignore[collections-named-tuple]
            False,
        ),
        (tuple[str, int], NamedNumber("a", ord("a")), True),
        (tuple[str, int], NamedNumber("e", math.e), False),
        (tuple[str, float], NamedNumber("e", math.e), True),
        (tuple[str, ...], NamedNumber("e", math.e), False),
        (tuple[float, ...], NamedNumber("e", math.e), False),
        (tuple[str, ...], NamedNumber("e", typing.cast(float, "10")), True),
        (tuple[str, ...], DuckTuple(), True),
        (TypeForm(tuple[typing.Literal["duck"], ...]), DuckTuple(), True),
        (tuple[str, str, str, str], DuckTuple(), False),
        (tuple[str, str, str], DuckTuple(), False),
        pt.param(
            TypeForm(tuple[typing.Literal["do"], ...]), DuckTuple(), False, marks=pt.mark.xfail
        ),
        (tuple, LyingTuple((1, 2, 3)), True),
        (tuple[int, ...], LyingTuple((1, 2, 3)), True),
        (tuple[int, int, int], LyingTuple((1, 2, 3)), False),
        (tuple[int, int, int, int], LyingTuple((1, 2, 3)), False),
        pt.param(
            RecursiveNamedTuple,
            RecursiveNamedTuple("oops"),  # mypy: ignore[arg-type]  # ty: ignore[invalid-argument-type]
            False,
            marks=pt.mark.xfail,
        ),
        (
            tuple[tuple[tuple[None]]],
            RecursiveNamedTuple(RecursiveNamedTuple(RecursiveNamedTuple(None))),
            True,
        ),
        (tuple[tuple[tuple[None]]], RecursiveNamedTuple(RecursiveNamedTuple(None)), False),
        # Type variables
        (typing.TypeVar("T"), "", True),
        (typing.TypeVar("T"), object(), True),
        (typing.TypeVar("T"), None, True),
        (typing.TypeVar("T", bound=str), str, False),
        (typing.TypeVar("T", bound=str), "str", True),
        (typing.TypeVar("T", bound=int | str), 2, True),
        (typing.TypeVar("T", bound=int | str), "str", True),
        (typing.TypeVar("T", bound=int | str), 3.5, False),
        (typing.TypeVar("U", bound=None), None, True),
        pt.param(
            typing.TypeVar("U", bound=None), object, False, marks=pt.mark.xfail
        ),  # see https://github.com/python/cpython/issues/129543
        (typing_extensions.TypeVar("T", bound=int), 3, True),
        (typing_extensions.TypeVar("T", bound=int), 3.5, False),
        (typing.TypeVar("T", bound=typing.TypeVar("U", bound=float)), 3.5, True),
        (typing.TypeVar("T", bound=typing.TypeVar("U", bound=float)), None, False),
        (typing.TypeVar("T", bound=float, infer_variance=True), 3.5, True),
        (typing.TypeVar("T", bound=float, infer_variance=True), None, False),
        (typing.TypeVar("T_co", bound=float, covariant=True), 2.0, True),
        (typing.TypeVar("T_co", bound=float, covariant=True), None, False),
        (typing.TypeVar("T_contra", bound=float, contravariant=True), 2.0, True),
        (typing.TypeVar("T_contra", bound=float, contravariant=True), None, False),
        (typing.TypeVar("T", str, int), None, False),
        (typing.TypeVar("T", str, int), "yes", True),
        (typing.TypeVar("T", str, int), 10, True),
        (typing.TypeVar("U", object, int), "yes", True),
        (typing.TypeVar("U", typing.Literal[0, 1], typing.Literal[1, 2]), 1, True),
        (typing.TypeVar("U", typing.Literal[0, 1], typing.Literal[1, 2]), 3, False),
        (typing.TypeVar("U", typing.Literal[0, 1], typing.Literal[1, 2]), 0, True),
        (typing_extensions.TypeVar("U", str, int), 2.5, False),
        (typing_extensions.TypeVar("U", str, int), 2, True),
        (typing_extensions.TypeVar("U", str, int), "2", True),
        (
            typing.TypeVar("U", typing.TypeVar("T", bound=int), typing.TypeVar("S", float, str)),
            0,
            True,
        ),
        (
            typing.TypeVar("U", typing.TypeVar("T", bound=int), typing.TypeVar("S", float, str)),
            0.5,
            True,
        ),
        (
            typing.TypeVar("U", typing.TypeVar("T", bound=int), typing.TypeVar("S", float, str)),
            "",
            True,
        ),
        (
            typing.TypeVar("U", typing.TypeVar("T", bound=int), typing.TypeVar("S", float, str)),
            None,
            False,
        ),
        (typing.TypeVar("U", None, int), None, True),
        (typing.TypeVar("U", None, int), "none", False),
        (typing.TypeVar("U", None, int), 7, True),
        (IdentityIntAlias, 8, True),
        (IdentityIntAlias, "f", False),
        (PairString, ("f", "f"), True),
        (PairString, (b"f", "f"), True),
        (PairString, (b"f", False), False),
        (PairString, (False, "no"), False),
        (PairString, ("x",), False),
    ],
)
def test_check_type(typ: TypeAnnotation, obj: object, succeeds: bool) -> None:
    pprint(typ, prefix="typ = ", file=sys.stderr)
    pprint(obj, prefix="obj = ", file=sys.stderr)
    assert check_type(typ, obj) == succeeds


@pt.mark.parametrize(
    "typ, behavior, obj, succeeds",
    [
        (typing.LiteralString, "raise", "", NestedUnknownTypeError),
        (typing.LiteralString, "allow", "", True),
        (typing.LiteralString, "disallow", "", False),
    ],
)
def test_unknown_type_behaviors(
    typ: TypeAnnotation,
    behavior: UnknownTypeBehavior,
    obj: object,
    succeeds: bool | type[Exception],
) -> None:
    with mock.patch.object(CONFIG, "unknown_type_behavior", behavior):
        if isinstance(succeeds, bool):
            assert check_type(typ, obj) == succeeds
        else:
            error_type = succeeds
            with pt.raises(error_type) as e:
                assert check_type(typ, obj)
            assert type(e.value) is error_type


def test_unknown_type_behavior_disallowed() -> None:
    behavior = CONFIG.unknown_type_behavior
    with pt.raises(ValueError):
        CONFIG.unknown_type_behavior = "not an option"  # mypy: ignore[assignment]  # ty: ignore[invalid-assignment]
    assert CONFIG.unknown_type_behavior == behavior
