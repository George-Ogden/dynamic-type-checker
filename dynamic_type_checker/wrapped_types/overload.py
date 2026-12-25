from collections.abc import Mapping
import types
import typing
from typing import Self, cast

import attrs

from .binding import FunctionBinding
from .callable import CallableType
from .signature import Signature


@attrs.frozen(slots=True)
class OverloadedFunctionType(CallableType):
    implementation_signature: Signature
    overloaded_signatures: tuple[Signature, ...]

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
        overloaded_signatures = tuple(
            Signature.from_function(cast(types.FunctionType, overload))
            for overload in typing.get_overloads(f)
        )
        return cls(fallback_signature.python_signature, fallback_signature, overloaded_signatures)

    def validate_default_arguments(self) -> None:
        self.implementation_signature.validate_default_arguments()

    def bind(self, args: tuple[object, ...], kwargs: Mapping[str, object]) -> FunctionBinding:
        return self.implementation_signature.bind(args, kwargs)
