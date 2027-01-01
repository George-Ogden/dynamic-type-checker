from typing import Self, TypeGuard

import attrs

from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TypeType(WrappedType):
    python_type: type

    def check(self, obj: object) -> TypeGuard[object]:
        return isinstance(obj, self.python_type)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, type):
            return cls(annotation)
        return None
