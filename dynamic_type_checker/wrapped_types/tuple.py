import typing
from typing import Self

import attrs
from attrs import field

from ..utils import TypeAnnotation, is_in
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TupleType(WrappedType):
    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        return HeterogeneousTupleType.from_annotation(annotation)  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


@attrs.frozen(slots=True, repr=True, str=False)
class HeterogeneousTupleType(WrappedType):
    types: tuple[WrappedType, ...] = field(converter=tuple)

    def __len__(self) -> int:
        return len(self.types)

    def check(self, obj: object) -> bool:
        return (
            isinstance(obj, tuple)
            and len(obj) == len(self)
            and all(typ.check(item) for typ, item in zip(self.types, obj, strict=True))
        )

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if is_in(typing.get_origin(annotation), (tuple, typing.Tuple)):  # ruff: ignore[non-pep585-annotation]
            return cls(
                annotation,
                map(WrappedType.validate, typing.get_args(annotation)),  # mypy: ignore[arg-type]
            )
        return None
