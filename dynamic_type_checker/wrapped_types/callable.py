from __future__ import annotations

import abc
from collections.abc import Mapping
import inspect
import types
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

    @classmethod
    def from_function(
        cls,
        f: types.FunctionType,
        /,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
    ) -> CallableType:
        from .overload import OverloadedFunctionType

        overloaded_type = OverloadedFunctionType.from_function(
            f, ignore_parameters=ignore_parameters, ignore_return=ignore_return
        )
        if not overloaded_type.overloaded_signatures:
            return overloaded_type.implementation_signature
        return overloaded_type
