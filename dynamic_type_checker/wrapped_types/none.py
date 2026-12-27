from typing import Self

import attrs
from attrs import field

from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class NoneType(WrappedType):
    python_type: None = field(default=None)

    def check(self, obj: object) -> bool:
        return obj is None

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is None:
            return cls(annotation)
        return None
