from __future__ import annotations

import abc
import inspect
import types
from typing import Any, Self, cast

import attrs
import wrapt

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

        @wrapt.decorator  # mypy: ignore[arg-type]  # ty: ignore[no-matching-overload]
        def wrap_decorator(
            f: types.FunctionType,
            instance: Any | None,
            args: tuple[Any, ...],
            kwargs: dict[str, Any],
        ) -> types.FunctionType:
            if getattr(wrapped, "__no_type_check__", False) is True:
                return f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                if instance is None:
                    binding = self.bind(
                        FunctionArguments(args, kwargs)  # mypy: ignore[arg-type]
                    )
                else:
                    binding = self.bind(
                        FunctionArguments((instance, *args), kwargs)  # mypy: ignore[arg-type]
                    )

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding.validate_arguments()

            return_value = f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding.validate_return_value(return_value)

            return return_value

        wrapped = cast(types.FunctionType, wrap_decorator(f))
        return wrapped
