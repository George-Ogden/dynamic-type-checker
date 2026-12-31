from collections.abc import Callable, Iterable
from types import SimpleNamespace
import typing
from typing import Literal, Self, cast

import attrs

from ..errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    NoMatchingOverloadError,
    OverloadDefaultArgumentsTypeCheckingError,
)
from ..utils import FunctionArguments
from .binding import CallableBinding, FunctionBinding, OverloadBinding, OverloadedFunctionBinding
from .callable import CallableType
from .signature import Signature


@attrs.frozen(slots=True, str=False, repr=True)
class OverloadedSignature:
    signature: Signature
    index: int  # zero-based index

    @property
    def display_index(self) -> int:  # one-based index
        return self.index + 1

    @classmethod
    def from_overloads(
        cls,
        overloads: Iterable[Callable],
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
    ) -> tuple[Self, ...]:
        return tuple(
            cls(
                Signature.from_callable(
                    getattr(overload, "__func__", overload),
                    ignore_parameters=ignore_parameters,
                    ignore_return=ignore_return,
                ),
                i,
            )
            for i, overload in enumerate(overloads)
        )

    def __str__(self) -> str:
        return str(self.signature)

    def bind(self, arguments: FunctionArguments, /) -> FunctionBinding:
        return self.signature.bind(arguments)

    def validate_default_arguments(self) -> None:
        try:
            self.signature.validate_default_arguments()
        except FunctionDefaultArgumentsTypeCheckingError as e:
            raise OverloadDefaultArgumentsTypeCheckingError.from_function_error(
                e, self.display_index
            ) from None


@attrs.frozen(slots=True)
class OverloadedFunctionType(CallableType):
    implementation_signature: Signature
    overloaded_signatures: tuple[OverloadedSignature, ...]
    allow_subtyping: bool

    @classmethod
    def from_callable(
        cls,
        f: Callable,
        /,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
        allow_subtyping: bool = False,
    ) -> Self:
        function = getattr(f, "__func__", f)
        if function is typing._overload_dummy:  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]
            raise ValueError(
                "Trying to look up overloads on an overloaded function with no implementation. Please add an empty implementation."
            )
        fallback_signature = Signature.from_callable(
            function,
            ignore_parameters=ignore_parameters,
            ignore_return=ignore_return,
            allow_subtyping=allow_subtyping,
        )
        overloaded_signatures = (
            ()
            if ignore_parameters
            else OverloadedSignature.from_overloads(
                typing.get_overloads(f),
                ignore_parameters=ignore_parameters,
                ignore_return=ignore_return,
            )
        )
        return cls(
            fallback_signature.python_signature,
            fallback_signature,
            overloaded_signatures,
            allow_subtyping=allow_subtyping,
        )

    @classmethod
    def from_name(
        cls, module_name: str, qualname: str, allow_subtyping: Literal[True] = True
    ) -> Self:
        fake_function = SimpleNamespace(__module__=module_name, __qualname__=qualname)
        fallback_signature = Signature.unchecked()
        overloaded_signatures = OverloadedSignature.from_overloads(
            typing.get_overloads(cast(Callable, fake_function))
        )
        return cls(
            fallback_signature.python_signature,
            fallback_signature,
            overloaded_signatures,
            allow_subtyping=allow_subtyping,
        )

    def validate_default_arguments(self) -> None:
        self.implementation_signature.validate_default_arguments()
        for overload in self.overloaded_signatures:
            overload.validate_default_arguments()

    def bind(self, arguments: FunctionArguments, /) -> CallableBinding:
        implementation_binding = self.implementation_signature.bind(arguments)
        overload_binding = self.bind_overload(arguments)
        if overload_binding is None:
            if self.allow_subtyping:
                return implementation_binding
            raise NoMatchingOverloadError(arguments)
        return OverloadedFunctionBinding(arguments, implementation_binding, overload_binding)

    def bind_overload(self, arguments: FunctionArguments, /) -> OverloadBinding | None:
        for overload in self.overloaded_signatures:
            try:
                binding = overload.bind(arguments)
                binding.validate_arguments()
            except (FunctionArgumentsTypeCheckingError, FunctionBindingError):
                continue
            else:
                return OverloadBinding(binding, overload.index)
        return None
