import types
import typing
from typing import Self, cast

import attrs

from ..errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    NoMatchingOverloadError,
    OverloadDefaultArgumentsTypeCheckingError,
)
from ..utils import FunctionArguments
from .binding import FunctionBinding, OverloadBinding, OverloadedFunctionBinding
from .callable import CallableType
from .signature import Signature


@attrs.frozen(slots=True, str=False, repr=True)
class OverloadedSignature:
    signature: Signature
    index: int  # zero-based index

    @property
    def display_index(self) -> int:  # one-based index
        return self.index + 1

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

    @classmethod
    def from_function(
        cls,
        f: types.FunctionType,
        /,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
    ) -> Self:
        fallback_signature = Signature.from_function(
            f, ignore_parameters=ignore_parameters, ignore_return=ignore_return
        )
        overloaded_signatures = (
            ()
            if ignore_parameters
            else tuple(
                OverloadedSignature(
                    Signature.from_function(
                        cast(types.FunctionType, overload),
                        ignore_parameters=ignore_parameters,
                        ignore_return=ignore_return,
                    ),
                    i,
                )
                for i, overload in enumerate(typing.get_overloads(f))
            )
        )
        return cls(fallback_signature.python_signature, fallback_signature, overloaded_signatures)

    def validate_default_arguments(self) -> None:
        self.implementation_signature.validate_default_arguments()
        for overload in self.overloaded_signatures:
            overload.validate_default_arguments()

    def bind(self, arguments: FunctionArguments, /) -> OverloadedFunctionBinding:
        return OverloadedFunctionBinding(
            arguments, self.implementation_signature.bind(arguments), self.bind_overload(arguments)
        )

    def bind_overload(self, arguments: FunctionArguments, /) -> OverloadBinding:
        for overload in self.overloaded_signatures:
            try:
                binding = overload.bind(arguments)
                binding.validate_arguments()
            except (FunctionArgumentsTypeCheckingError, FunctionBindingError):
                continue
            else:
                return OverloadBinding(binding, overload.index)
        raise NoMatchingOverloadError(arguments)
