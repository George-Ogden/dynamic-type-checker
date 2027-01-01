from typing import Self, TypeGuard

import attrs

from ..config import CONFIG
from ..errors.unknown import UnknownTypeError
from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class UnknownType(WrappedType):
    def check(self, obj: object) -> TypeGuard[object]:
        match CONFIG.unknown_type_behavior:
            case "allow":
                return True
            case "disallow":
                return False
            case "raise":
                raise UnknownTypeError(self.python_type)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self:
        if CONFIG.unknown_type_behavior == "raise":
            raise UnknownTypeError(annotation)
        return cls(annotation)
