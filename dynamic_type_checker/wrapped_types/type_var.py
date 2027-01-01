import typing
from typing import Self, TypeGuard

import attrs
from attrs import field, validators

from ..utils import TypeAnnotation
from .any import AnyType, WrappedType
from .union import UnionType


@attrs.frozen(slots=True, repr=True, str=False)
class TypeVarType(WrappedType):
    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        return ConstrainedTypeVarType.from_annotation(
            annotation
        ) or BoundTypeVarType.from_annotation(annotation)  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


@attrs.frozen(slots=True, repr=True, str=False)
class BoundTypeVarType(WrappedType):
    bound: WrappedType = field(default=AnyType())

    def check(self, obj: object) -> TypeGuard[object]:
        return self.bound.check(obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, typing.TypeVar):
            assert annotation.__constraints__ == ()
            if annotation.__bound__ is None:
                return cls(annotation)
            return cls(annotation, WrappedType.validate(annotation.__bound__))
        return None


@attrs.frozen(slots=True, repr=True, str=False)
class ConstrainedTypeVarType(WrappedType):
    constraints: tuple[WrappedType, ...] = field(converter=tuple, validator=validators.min_len(1))

    def check(self, obj: object) -> TypeGuard[object]:
        return UnionType(
            self.python_type,
            self.constraints,  # mypy: ignore[arg-type]
        ).check(obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, typing.TypeVar) and annotation.__constraints__:
            assert annotation.__bound__ is None
            return cls(
                annotation,
                map(
                    WrappedType.validate,  # mypy: ignore[arg-type]
                    annotation.__constraints__,
                ),
            )
        return None
