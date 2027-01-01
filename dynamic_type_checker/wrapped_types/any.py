import typing
from typing import Any, Self, TypeGuard

import attrs
from attrs import field
from typing_extensions import TypeForm

from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class AnyType(WrappedType):
    python_type: TypeForm[Any] = field(default=typing.Any)

    def check(self, obj: object) -> TypeGuard[object]:
        return True

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is typing.Any:
            return cls(annotation)
        return None
