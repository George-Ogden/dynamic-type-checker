from collections.abc import Callable
import inspect
from typing import Self

from attr import field
import attrs
from frozendict import frozendict

from ..errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    InvalidDefaultArguments,
)
from ..utils import FunctionArguments
from .binding import FunctionBinding, ParameterBindings
from .callable import CallableType
from .function_annotations import Parameter, ReturnAnnotation


@attrs.frozen(slots=True, repr=True, str=False)
class Signature(CallableType):
    parameters: frozendict[str, Parameter] = field(converter=frozendict)
    return_annotation: ReturnAnnotation
    allow_subtyping: bool = False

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
        return cls.from_signature(
            signature=inspect.signature(function),
            ignore_parameters=ignore_parameters,
            ignore_return=ignore_return,
            allow_subtyping=allow_subtyping,
        )

    @classmethod
    def from_signature(
        cls,
        /,
        signature: inspect.Signature,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
        allow_subtyping: bool = False,
    ) -> Self:
        if ignore_parameters:
            signature = signature.replace(parameters=Parameter.unchecked_raw())
        if ignore_return:
            signature = signature.replace(return_annotation=ReturnAnnotation.unchecked_raw())

        parameters = {
            parameter.name: parameter
            for parameter in Parameter.from_parameters(signature.parameters.values())
        }
        return_annotation = ReturnAnnotation.from_annotation(signature.return_annotation)
        return cls(
            signature,
            parameters,  # mypy: ignore[arg-type]
            return_annotation,
            allow_subtyping=allow_subtyping,
        )

    def __str__(self) -> str:
        return str(self.python_signature)

    @property
    def python_signature(self) -> inspect.Signature:
        return self.python_type

    def validate_default_arguments(self) -> None:
        invalid_arguments = [
            default_argument
            for parameter in self.parameters.values()
            if (default_argument := parameter.invalid_default_argument()) is not None
        ]
        if invalid_arguments:
            raise FunctionDefaultArgumentsTypeCheckingError(
                InvalidDefaultArguments(invalid_arguments)  # mypy: ignore[arg-type]
            )

    def bind(self, arguments: FunctionArguments, /) -> FunctionBinding:
        try:
            binding = self._bind_untyped(arguments)
            binding.validate_arguments()
        except (FunctionBindingError, FunctionArgumentsTypeCheckingError) as e:
            if self.allow_subtyping:
                return self.unchecked()._bind_untyped(arguments)
            raise e
        return binding

    def _bind_untyped(self, arguments: FunctionArguments, /) -> FunctionBinding:
        try:
            bound_arguments = self.python_signature.bind(*arguments.args, **arguments.kwargs)
            bound_arguments.apply_defaults()
        except TypeError as e:
            raise FunctionBindingError(arguments, e) from None
        return FunctionBinding(
            arguments,
            ParameterBindings.from_binding(bound_arguments, self.parameters),
            self.return_annotation,
        )

    @classmethod
    def unchecked_raw(cls) -> inspect.Signature:
        return inspect.Signature(
            Parameter.unchecked_raw(), return_annotation=ReturnAnnotation.unchecked_raw()
        )

    @classmethod
    def unchecked(cls) -> Self:
        """A signature that allows all arguments and return types."""
        return cls.from_signature(cls.unchecked_raw())
