from collections.abc import Iterable
import enum
import itertools
import types
import typing
from typing import Self, TypeGuard

import attrs
from attrs import field

from ..errors.cyclic_type import prevent_cycles
from ..errors.malformed_type import InvalidLiteralValueError, MissingTypeArgumentsError
from ..utils import TypeAnnotation
from .wrapped import WrappedType

type LiteralValueBound = int | bool | str | bytes | enum.Enum | None


@attrs.frozen(slots=True, repr=True, str=False)
class LiteralValue[T: LiteralValueBound]:
    python_value: T

    def check(self, obj: object) -> bool:
        if type(self.python_value) is type(obj):
            if isinstance(self.python_value, enum.Enum | types.NoneType):
                return self.python_value is obj
            return self.python_value == obj
        return False

    @classmethod
    def from_annotations(cls, annotations: tuple[TypeAnnotation, ...]) -> Iterable[Self]:
        return tuple(
            itertools.chain.from_iterable(
                cls.from_annotation(annotation) for annotation in annotations
            )
        )

    @classmethod
    @prevent_cycles
    def from_annotation(cls, annotation: TypeAnnotation, /) -> Iterable[Self]:
        if isinstance(annotation, typing.TypeAliasType):
            return cls.from_annotation(annotation.__value__)
        if typing.get_origin(annotation) is typing.Literal:
            return cls.from_annotations(typing.get_args(annotation))
        if isinstance(annotation, LiteralValueBound.__value__):
            return (cls(annotation),)
        raise InvalidLiteralValueError(annotation)


@attrs.frozen(slots=True, repr=True, str=False)
class LiteralType(WrappedType):
    literal_values: tuple[LiteralValue, ...] = field(converter=tuple)

    def check(self, obj: object) -> TypeGuard[LiteralValueBound]:
        return any(value.check(obj) for value in self.literal_values)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is typing.Literal:
            raise MissingTypeArgumentsError(annotation)
        if typing.get_origin(annotation) is typing.Literal:
            return cls(
                annotation,
                LiteralValue.from_annotations(
                    typing.get_args(annotation)
                ),  # mypy: ignore[arg-type]
            )
        return None
