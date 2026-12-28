from __future__ import annotations

from typing import ClassVar

from ..utils import TypeAnnotation
from .base import DynamicTypeCheckingError


class _UnnestedError(DynamicTypeCheckingError):
    nested_error: ClassVar[type[_NestedError]]

    def __init__(self, annotation: TypeAnnotation) -> None:
        self.annotation = annotation


class _NestedError[T: _UnnestedError](_UnnestedError, DynamicTypeCheckingError):
    def __init__(self, annotation: TypeAnnotation, nested_error: T) -> None:
        super().__init__(annotation)
        assert not isinstance(nested_error, _NestedError)
        self.error = nested_error
