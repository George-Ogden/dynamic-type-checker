from collections.abc import Iterable, Iterator, Mapping
import inspect
import types
from typing import Any, Literal, Self

from attr import field
import attrs
from frozendict import frozendict

from ..errors.function_checking import (
    FunctionArgumentsTypeCheckingError,
    FunctionBindingError,
    FunctionDefaultArgumentsTypeCheckingError,
    FunctionReturnTypeCheckingError,
    InvalidArgument,
    InvalidArguments,
    InvalidDefaultArgument,
    InvalidDefaultArguments,
    InvalidReturnValue,
)
from ..utils import TypeAnnotation
from .callable import CallableType
from .wrapped import WrappedType

type ParameterKind = Literal[  # mypy: ignore[valid-type]
    inspect.Parameter.POSITIONAL_ONLY,
    inspect.Parameter.POSITIONAL_OR_KEYWORD,
    inspect.Parameter.KEYWORD_ONLY,
    inspect.Parameter.VAR_POSITIONAL,
    inspect.Parameter.VAR_KEYWORD,
]


@attrs.frozen(slots=True, repr=True, str=False)
class EmptyAnnotation(WrappedType):
    python_type: type[inspect._empty] = field(default=inspect._empty)

    def check(self, obj: object) -> bool:
        return True

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is inspect._empty:
            return cls(annotation)
        return None


@attrs.frozen(slots=True, repr=True, str=False)
class Parameter:
    python_parameter: inspect.Parameter
    name: str
    typ: WrappedType
    kind: ParameterKind = field(kw_only=True)
    default: Any = field(kw_only=True, default=inspect._empty)

    @classmethod
    def from_parameter(cls, parameter: inspect.Parameter) -> Self:
        return cls(
            parameter,
            name=parameter.name,
            typ=WrappedType.validate(parameter.annotation),
            kind=parameter.kind,
            default=parameter.default,
        )

    @classmethod
    def from_parameters(cls, parameters: Iterable[inspect.Parameter]) -> Iterator[Self]:
        return map(cls.from_parameter, parameters)

    def __str__(self) -> str:
        return str(self.python_parameter)

    def invalid_default_argument(self) -> InvalidDefaultArgument | None:
        if self.check(self.default):
            return None
        return InvalidDefaultArgument(self)

    def check(self, argument: object) -> bool:
        if argument is inspect._empty:
            return True
        match self.kind:
            case inspect.Parameter.VAR_POSITIONAL:
                assert isinstance(argument, tuple)
                return all(self.typ.check(arg) for arg in argument)
            case inspect.Parameter.VAR_KEYWORD:
                assert isinstance(argument, dict)
                return all(self.typ.check(arg) for arg in argument.values())
            case _:
                return self.typ.check(argument)


@attrs.frozen(slots=True, repr=True, str=False)
class ReturnAnnotation:
    typ: WrappedType

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self:
        return cls(WrappedType.validate(annotation))

    def __str__(self) -> str:
        return str(self.typ)

    def invalid_return_value(self, return_value: object) -> InvalidReturnValue | None:
        if self.typ.check(return_value):
            return None
        return InvalidReturnValue(self, return_value)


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


@attrs.frozen(slots=True, repr=True, str=False)
class Signature(CallableType):
    python_type: inspect.Signature  # mypy: ignore[assignment]  # ty: ignore[incompatible-attribute-override]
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
        return cls.from_signature(
            signature=inspect.signature(f),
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

    def bind(self, args: tuple[object, ...], kwargs: Mapping[str, object]) -> FunctionBinding:
        try:
            binding = self.python_signature.bind(*args, **kwargs)
            binding.apply_defaults()
        except TypeError as e:
            raise FunctionBindingError(e) from e
        return FunctionBinding(
            ParameterBindings.from_binding(binding, self.parameters), self.return_annotation
        )
