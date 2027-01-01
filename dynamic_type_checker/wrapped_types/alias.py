import typing
from typing import Self, TypeGuard

import attrs
import typing_extensions

from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TypeAliasType(WrappedType):
    wrapped_type: WrappedType

    def check(self, obj: object) -> TypeGuard[object]:
        return self.wrapped_type.check(obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, (typing.TypeAliasType, typing_extensions.TypeAliasType)):
            return cls(annotation, WrappedType.validate(annotation.__value__))
        return None
