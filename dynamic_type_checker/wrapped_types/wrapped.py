from __future__ import annotations

import abc
from typing import ClassVar, Self

import attrs

from ..errors import MalformedTypeError
from ..errors.malformed_type import NestedMalformedTypeError
from ..utils import TypeAnnotation, format_type


@attrs.frozen(slots=True)
class WrappedType(abc.ABC):
    _wrapped_types: ClassVar[list[type[WrappedType]]] = []
    python_type: TypeAnnotation

    def __str__(self) -> str:
        return format_type(self.python_type)

    @abc.abstractmethod
    def check(self, obj: object) -> bool:
        raise NotImplementedError()

    @classmethod
    @abc.abstractmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        raise NotImplementedError()

    @classmethod
    def validate(cls, annotation: TypeAnnotation) -> WrappedType:
        try:
            for wrapped_type_cls in cls._wrapped_types:
                wrapped_type = wrapped_type_cls.from_annotation(annotation)
                if wrapped_type is not None:
                    return wrapped_type
        except NestedMalformedTypeError as e:
            raise NestedMalformedTypeError(annotation, e.error) from None
        except MalformedTypeError as e:
            raise NestedMalformedTypeError(annotation, e) from None
        raise AssertionError("Unreachable")


def register_wrapped_type[T: type[WrappedType]](cls: T) -> T:
    WrappedType._wrapped_types.append(cls)
    return cls
