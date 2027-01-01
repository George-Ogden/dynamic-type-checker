import typing
from typing import Self, TypeGuard

import attrs
from attrs import field

from ..utils import TypeAnnotation, is_in
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TupleType(WrappedType):
    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        return HomogeneousTupleType.from_annotation(
            annotation
        ) or HeterogeneousTupleType.from_annotation(annotation)  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


@attrs.frozen(slots=True, repr=True, str=False)
class HomogeneousTupleType(WrappedType):
    inner: WrappedType

    def check(self, obj: object) -> TypeGuard[tuple]:
        return isinstance(obj, tuple) and all(self.inner.check(item) for item in obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if is_in(typing.get_origin(annotation), (tuple, typing.Tuple)):  # ruff: ignore[non-pep585-annotation]
            args = typing.get_args(annotation)
            if len(args) == 2 and args[1] is Ellipsis:
                return cls(annotation, WrappedType.validate(args[0]))
        return None


@attrs.frozen(slots=True, repr=True, str=False)
class HeterogeneousTupleType(WrappedType):
    types: tuple[WrappedType, ...] = field(converter=tuple)

    def __len__(self) -> int:
        return len(self.types)

    def check(self, obj: object) -> TypeGuard[tuple]:
        return (
            isinstance(obj, tuple)
            and len(obj) == len(self)
            and (type(obj) is tuple or self.check(tuple(obj)))
            and all(typ.check(obj[i]) for i, typ in enumerate(self.types))
        )

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if is_in(typing.get_origin(annotation), (tuple, typing.Tuple)):  # ruff: ignore[non-pep585-annotation]
            return cls(
                annotation,
                map(WrappedType.validate, typing.get_args(annotation)),  # mypy: ignore[arg-type]
            )
        return None
