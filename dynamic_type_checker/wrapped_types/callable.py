import abc
from collections.abc import Mapping
import inspect
from typing import Self

import attrs

from ..utils import TypeAnnotation
from .binding import FunctionBinding
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class CallableType(WrappedType, abc.ABC):
    python_type: inspect.Signature  # mypy: ignore[assignment]  # ty: ignore[incompatible-attribute-override]

    @property
    def python_signature(self) -> inspect.Signature:
        return self.python_type

    def check(self, obj: object) -> bool:
        raise NotImplementedError()

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        raise NotImplementedError()

    @abc.abstractmethod
    def validate_default_arguments(self) -> None:
        raise NotImplementedError()

    @abc.abstractmethod
    def bind(self, args: tuple[object, ...], kwargs: Mapping[str, object]) -> FunctionBinding:
        raise NotImplementedError()
