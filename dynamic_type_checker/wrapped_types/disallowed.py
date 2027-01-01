import types
import typing
from typing import Never, TypeGuard

import attrs

from ..errors.malformed_type import ExplicitlyDisallowedTypeError
from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, init=False)
class DisallowedTypes(WrappedType):
    """
    Explicitly disallow some types during the validation process.
    This class cannot be instantiated.
    It prevents `UnknownTypeError` from things that cannot be type annotations (like a list).
    """

    def __init__(self) -> None:
        raise ValueError("Disallowed type cannot be instantiated.")

    def check(self, obj: object) -> TypeGuard[Never]:
        raise NotImplementedError()

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> None:
        if isinstance(annotation, (tuple, types.FunctionType, bool, list)) or not (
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
            raise ExplicitlyDisallowedTypeError(annotation)
