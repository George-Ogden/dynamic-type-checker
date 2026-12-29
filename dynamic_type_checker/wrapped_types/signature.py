import inspect
import sys
import types
from typing import Self

from attr import field
import attrs
from frozendict import frozendict

from ..errors.function_checking import (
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

    @classmethod
    def from_function(
        cls,
        f: types.FunctionType,
        /,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
    ) -> Self:
        assert isinstance(f, types.FunctionType)
        if sys.version_info >= (3, 14):
            import annotationlib

            python_signature = inspect.signature(
                f, annotation_format=annotationlib.Format.FORWARDREF
            )
        else:
            python_signature = inspect.signature(f)
        return cls.from_signature(
            signature=python_signature,
            ignore_parameters=ignore_parameters,
            ignore_return=ignore_return,
        )

    @classmethod
    def from_signature(
        cls,
        /,
        signature: inspect.Signature,
        *,
        ignore_parameters: bool = False,
        ignore_return: bool = False,
    ) -> Self:
        if ignore_parameters:
            signature = signature.replace(
                parameters=(
                    inspect.Parameter("args", inspect.Parameter.VAR_POSITIONAL),
                    inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD),
                )
            )
        if ignore_return:
            signature = signature.replace(return_annotation=inspect._empty)

        parameters = {
            parameter.name: parameter
            for parameter in Parameter.from_parameters(signature.parameters.values())
        }
        return_annotation = ReturnAnnotation.from_annotation(signature.return_annotation)
        return cls(signature, parameters, return_annotation)  # mypy: ignore[arg-type]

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
            binding = self.python_signature.bind(*arguments.args, **arguments.kwargs)
            binding.apply_defaults()
        except TypeError as e:
            raise FunctionBindingError(arguments, e) from None
        return FunctionBinding(
            arguments,
            ParameterBindings.from_binding(binding, self.parameters),
            self.return_annotation,
        )
