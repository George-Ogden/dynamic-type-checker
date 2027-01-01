import types
import typing
from typing import Self, TypeGuard

import attrs
from attrs import field

from ..errors.malformed_type import MissingTypeArgumentsError
from ..utils import TypeAnnotation, is_in
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class UnionType(WrappedType):
    types: tuple[WrappedType, ...] = field(converter=tuple)

    def check(self, obj: object) -> TypeGuard[object]:
        return any(wrapped_type.check(obj) for wrapped_type in self.types)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if is_in(annotation, (typing.Union, types.UnionType)):
            raise MissingTypeArgumentsError(annotation)
        if is_in(typing.get_origin(annotation), (typing.Union, types.UnionType)):
            return cls(
                annotation,
                map(WrappedType.validate, typing.get_args(annotation)),  # mypy: ignore[arg-type]
            )
        return None
