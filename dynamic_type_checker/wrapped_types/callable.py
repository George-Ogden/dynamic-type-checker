from __future__ import annotations

import abc
import functools
import inspect
import types
from typing import Any, Self

import attrs

from ..errors import FunctionTypeCheckingError
from ..utils import FunctionArguments, TypeAnnotation
from .binding import CallableBinding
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
    def bind(self, arguments: FunctionArguments, /) -> CallableBinding:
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

    def wrap(self, f: types.FunctionType, /) -> types.FunctionType:
        with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
            self.validate_default_arguments()

        @functools.wraps(f)
        def validate_function(*args: Any, **kwargs: Any) -> Any:
            if getattr(validate_function, "__no_type_check__", False) is True:
                return f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding = self.bind(
                    FunctionArguments(args, kwargs)  # mypy: ignore[arg-type]
                )

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding.validate_arguments()

            return_value = f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding.validate_return_value(return_value)

            return return_value

        # Needed for distinguishing overloads.
        # See https://github.com/python/cpython/blob/e210241cb9bfba7abd0e4e3d5f4bfdd7bbdf228f/Lib/typing.py#L2738-L2743 # codespell:ignore
        validate_function.__code__ = validate_function.__code__.replace(  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]
            co_firstlineno=f.__code__.co_firstlineno
        )
        return validate_function  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]
