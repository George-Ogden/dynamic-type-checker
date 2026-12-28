import typing
from typing import Self

import attrs
from attrs import field

from ..utils import TypeAnnotation
from .any import AnyType, WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TypeVarType(WrappedType):
    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        return BoundTypeVarType.from_annotation(annotation)  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


@attrs.frozen(slots=True, repr=True, str=False)
class BoundTypeVarType(WrappedType):
    bound: WrappedType = field(default=AnyType())

    def check(self, obj: object) -> bool:
        return self.bound.check(obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, typing.TypeVar):
            assert annotation.__constraints__ == ()
            if annotation.__bound__ is None:
                return cls(annotation)
            return cls(annotation, WrappedType.validate(annotation.__bound__))
        return None


class ConstrainedTypeVarType(WrappedType): ...
