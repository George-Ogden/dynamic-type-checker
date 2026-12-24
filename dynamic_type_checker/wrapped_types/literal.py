from collections.abc import Iterable
import enum
import itertools
import types
import typing
from typing import Self

import attrs
from attrs import field

from ..errors import MalformedTypeError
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
        return itertools.chain.from_iterable(
            cls.from_annotation(annotation) for annotation in annotations
        )

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Iterable[Self]:
        if isinstance(annotation, typing.TypeAliasType):
            return cls.from_annotation(annotation.__value__)
        if typing.get_origin(annotation) is typing.Literal:
            return cls.from_annotations(typing.get_args(annotation))
        if isinstance(annotation, LiteralValueBound.__value__):
            return (cls(annotation),)
        raise MalformedTypeError(
            annotation,
            extra_msg=f"{typing.Literal} types may only contain primitive values, enum values, nested literals or aliases to literal types.",
        )


@attrs.frozen(slots=True, repr=True, str=False)
class LiteralType(WrappedType):
    literal_values: tuple[LiteralValue, ...] = field(converter=tuple)

    def check(self, obj: object) -> bool:
        return any(value.check(obj) for value in self.literal_values)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is typing.Literal:
            raise MalformedTypeError(annotation)
        if typing.get_origin(annotation) is typing.Literal:
            return cls(annotation, LiteralValue.from_annotations(typing.get_args(annotation)))
        return None
