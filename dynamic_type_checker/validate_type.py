# mypy: disable-error-code="return"
# ruff: file-ignore[implicit-return]
import enum
import types
import typing
from typing import Literal

from .config import CONFIG
from .errors import CyclicTypeError, MalformedTypeError, UnknownTypeError
from .type_alias_graph import TypeAliasGraph
from .utils import TypeAnnotation, is_in


def validate_type(typ: TypeAnnotation) -> None:
    _validate_type(typ, typ)


type SubValidator = typing.Callable[[TypeAnnotation, TypeAnnotation], Literal[True] | None]
_type_sub_validators: list[SubValidator] = []


def _validate_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> None:
    for sub_validator in _type_sub_validators:
        if sub_validator(typ, original_typ):
            return
    validate_unknown_type(typ, original_typ)


def register_sub_validator[T: SubValidator](sub_validator: T) -> T:
    _type_sub_validators.append(sub_validator)
    return sub_validator


@register_sub_validator
def validate_missing_arguments(typ: TypeAnnotation, original_typ: TypeAnnotation) -> None:
    if is_in(typ, (typing.Literal, typing.Union)):
        raise MalformedTypeError(
            original_typ, extra_msg=MalformedTypeError.requires_arguments_msg(typ)
        )


@register_sub_validator
def validate_any_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if typ is typing.Any:
        return True


@register_sub_validator
def validate_never_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if is_in(typ, (typing.NoReturn, typing.Never)):
        return True


@register_sub_validator
def validate_none_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if typ is None:
        return True


@register_sub_validator
def validate_literal_type(
    typ: TypeAnnotation, original_typ: TypeAnnotation
) -> Literal[True] | None:
    if typing.get_origin(typ) is typing.Literal:
        for type_arg in typing.get_args(typ):
            _validate_literal_arg(type_arg, original_typ)
        return True


def _validate_literal_arg(typ: TypeAnnotation, original_typ: TypeAnnotation) -> None:
    if isinstance(typ, typing.TypeAliasType):
        _validate_literal_arg(typ.__value__, original_typ)
    elif typing.get_origin(typ) is typing.Literal:
        for type_arg in typing.get_args(typ):
            _validate_literal_arg(type_arg, original_typ)
    elif not isinstance(typ, int | bool | str | bytes | enum.Enum | types.NoneType):
        raise MalformedTypeError(
            original_typ,
            extra_msg=f"{typing.Literal} types may only contain primitive values, enum values, nested literals or aliases to literal types.",
        )


@register_sub_validator
def validate_type_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if isinstance(typ, type):
        return True


@register_sub_validator
def validate_union_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if is_in(typing.get_origin(typ), (typing.Union, types.UnionType)):
        for arg in typing.get_args(typ):
            _validate_type(arg, original_typ)
        return True


@register_sub_validator
def validate_type_alias(typ: TypeAnnotation, original_typ: TypeAnnotation) -> Literal[True] | None:
    if isinstance(typ, typing.TypeAliasType):
        if (cycle := TypeAliasGraph.find_cycle(typ)) is not None:
            raise CyclicTypeError(original_typ, cycle)
        _validate_type(typ.__value__, original_typ)
        return True


def validate_unknown_type(typ: TypeAnnotation, original_typ: TypeAnnotation) -> None:
    match CONFIG.unknown_type_behaviour:
        case "allow" | "disallow":
            return
        case _:
            raise UnknownTypeError(typ, None)
