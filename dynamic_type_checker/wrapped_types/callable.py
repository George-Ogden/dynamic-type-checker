from __future__ import annotations

import abc
from collections.abc import Callable
import inspect
from typing import Any, Self, TypeGuard

import attrs
import wrapt

from ..errors import FunctionTypeCheckingError
from ..utils import FunctionArguments, TypeAnnotation
from .binding import CallableBinding
from .wrapped import WrappedType


class FunctionTypeCheckingProxy(wrapt.FunctionWrapper):
    __dynamic_type_checking_enabled__: bool = True

    def __disable_wrapping__(self) -> Self:
        self.__dynamic_type_checking_enabled__ = False
        return self.__wrapped__  # mypy: ignore[return-value]  # ty: ignore[invalid-explicit-return]


@attrs.frozen(slots=True, repr=True, str=False)
class CallableType(WrappedType[Callable], abc.ABC):
    python_type: inspect.Signature  # mypy: ignore[assignment]  # ty: ignore[incompatible-attribute-override]

    @property
    def python_signature(self) -> inspect.Signature:
        return self.python_type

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
    def from_callable(
        cls,
        f: Callable,
        /,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
        allow_subtyping: bool = False,
    ) -> CallableType:
        from .overload import OverloadedFunctionType

        overloaded_type = OverloadedFunctionType.from_callable(
            f,
            ignore_parameters=ignore_parameters,
            ignore_return=ignore_return,
            allow_subtyping=allow_subtyping,
        )
        if not overloaded_type.overloaded_signatures:
            return overloaded_type.implementation_signature
        return overloaded_type

    def check(self, obj: object) -> TypeGuard[Callable]:
        return inspect.isfunction(obj) or inspect.ismethoddescriptor(obj) or callable(obj)

    def wrap_unchecked[**P, R](self, f: Callable[P, R], /) -> Callable[P, R]:
        with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
            self.validate_default_arguments()

        @wrapt.decorator(proxy=FunctionTypeCheckingProxy)
        def wrap_decorator(
            f: Callable, instance: Any | None, args: tuple[Any, ...], kwargs: dict[str, Any]
        ) -> Callable:
            if (
                getattr(wrapped, "__no_type_check__", False) is True
                or not wrapped.__dynamic_type_checking_enabled__
            ):
                return f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding = self.bind(FunctionArguments.from_wrapt_arguments(instance, args, kwargs))

            return_value = f(*args, **kwargs)

            with FunctionTypeCheckingError.wrap_auxiliary_error(f, self):
                binding.validate_return_value(return_value)

            return return_value

        wrapped = wrap_decorator(f)
        return wrapped
