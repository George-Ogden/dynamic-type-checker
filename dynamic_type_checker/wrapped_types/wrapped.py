from __future__ import annotations

import abc
from typing import ClassVar, Self

import attrs

from ..errors.cyclic_type import prevent_cycles
from ..errors.nested import _NestedError, _UnnestedError
from ..utils import TypeAnnotation, format_type


@attrs.frozen(slots=True, repr=True)
class WrappedType(abc.ABC):
    _wrapped_types: ClassVar[list[type[WrappedType]]] = []
    python_type: TypeAnnotation

    def __str__(self) -> str:
        return format_type(self.python_type)

    @abc.abstractmethod
    def check(self, obj: object) -> bool:
        """
        Check whether an object belongs to this type.

        Unless the settings have changed since the type was validated, this should not generate errors.
        """
        raise NotImplementedError()

    @classmethod
    @abc.abstractmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        """Try to convert the annotation into the given wrapped type."""
        raise NotImplementedError()

    @classmethod
    def validate(cls, annotation: TypeAnnotation, /) -> WrappedType:
        """
        Convert an annotation into a known type.

        This will raise a `MalformedTypeError` if the type is invalid.
        Based on the settings, it will raise an `UnknownTypeError` if the type is unknown.
        This can then be used for checking.
        """
        return cls._validate_with_error_nesting(annotation)

    @classmethod
    def _validate_with_error_nesting(cls, annotation: TypeAnnotation, /) -> WrappedType:
        try:
            return cls._annotation_from_subtypes(annotation)
        except _NestedError as e:
            raise type(e)(annotation, e.error) from None
        except _UnnestedError as e:
            raise e.nested_error(annotation, e) from None

    @classmethod
    @prevent_cycles
    def _annotation_from_subtypes(cls, annotation: TypeAnnotation, /) -> WrappedType:
        for wrapped_type_cls in cls._wrapped_types:
            wrapped_type = wrapped_type_cls.from_annotation(annotation)
            if wrapped_type is not None:
                return wrapped_type
        raise AssertionError("Unreachable")


def register_wrapped_type[T: type[WrappedType]](cls: T) -> T:
    WrappedType._wrapped_types.append(cls)
    return cls
