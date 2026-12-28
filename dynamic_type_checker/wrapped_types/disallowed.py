import types
import typing

import attrs

from ..errors.malformed_type import ExplicitlyDisallowedTypeError
from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, init=False)
class DisallowedTypes(WrappedType):
    def __init__(self) -> None:
        raise ValueError("Disallowed type cannot be instantiated.")

    def check(self, obj: object) -> bool:
        raise NotImplementedError()

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> None:
        if isinstance(annotation, (tuple, types.FunctionType, bool, list)):
            raise ExplicitlyDisallowedTypeError(annotation)
        if (
            isinstance(
                annotation,
                (
                    type,
                    typing.GenericAlias,  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]
                    typing._SpecialForm,
                    str,
                    typing.ForwardRef,
                ),
            )
            or typing.get_origin(annotation) is not None
            or getattr(type(annotation), "__module__", "") in ("typing", "typing_extensions")
        ):
            return
        raise ExplicitlyDisallowedTypeError(annotation)
