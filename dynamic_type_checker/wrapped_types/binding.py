from collections.abc import Iterator, Mapping
import inspect
from typing import Self

from attr import field
import attrs

from ..errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionReturnTypeCheckingError,
    InvalidArgument,
    InvalidArguments,
)
from .function_annotations import Parameter, ReturnAnnotation


@attrs.frozen(slots=True)
class ParameterBinding:
    parameter: Parameter
    argument: object

    def invalid_argument(self) -> InvalidArgument | None:
        if self.parameter.check(self.argument):
            return None
        return InvalidArgument(self)


@attrs.frozen(slots=True)
class ParameterBindings:
    bindings: tuple[ParameterBinding, ...] = field(converter=tuple)

    @classmethod
    def from_binding(
        cls, binding: inspect.BoundArguments, parameters: Mapping[str, Parameter]
    ) -> Self:
        return cls(
            ParameterBinding(parameter, binding.arguments[name])  # mypy: ignore[misc]
            for name, parameter in parameters.items()
        )

    def __len__(self) -> int:
        return len(self.bindings)

    def __iter__(self) -> Iterator[ParameterBinding]:
        return iter(self.bindings)

    def invalid_arguments(self) -> InvalidArguments | None:
        invalid_arguments = [
            invalid_argument
            for argument_binding in self
            if (invalid_argument := argument_binding.invalid_argument()) is not None
        ]
        if invalid_arguments:
            return InvalidArguments(invalid_arguments)  # mypy: ignore[arg-type]
        return None


@attrs.frozen(slots=True)
class FunctionBinding:
    parameter_bindings: ParameterBindings
    return_annotation: ReturnAnnotation

    def validate_arguments(self) -> None:
        invalid_arguments = self.parameter_bindings.invalid_arguments()
        if invalid_arguments is not None:
            raise FunctionArgumentsTypeCheckingError(invalid_arguments)

    def validate_return_value(self, return_value: object) -> None:
        invalid_return = self.return_annotation.invalid_return_value(return_value)
        if invalid_return:
            raise FunctionReturnTypeCheckingError(invalid_return)
