import typing
from typing import Never, Self, TypeGuard

import attrs
from attrs import field
from typing_extensions import TypeForm

from ..utils import TypeAnnotation, is_in
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class NeverType(WrappedType):
    python_type: TypeForm[Never] = field(default=typing.Never)  # mypy: ignore[assignment]

    def check(self, obj: object) -> TypeGuard[typing.Never]:
        return False

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if is_in(annotation, (typing.NoReturn, typing.Never)):
            return cls(annotation)  # mypy: ignore[arg-type]
        return None
