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
    FunctionWithSignature,
    InvalidArgument,
    InvalidDefaultArgument,
    InvalidReturnValue,
)
from ..utils import TypeAnnotation
from .wrapped import WrappedType

type ParameterKind = Literal[  # mypy: ignore[valid-type]
    inspect.Parameter.POSITIONAL_ONLY,
    inspect.Parameter.POSITIONAL_OR_KEYWORD,
    inspect.Parameter.KEYWORD_ONLY,
    inspect.Parameter.VAR_POSITIONAL,
    inspect.Parameter.VAR_KEYWORD,
]


@attrs.frozen(slots=True)
class EmptyAnnotation(WrappedType):
    python_type: type[inspect._empty] = field(default=inspect._empty)

    def check(self, obj: object) -> bool:
        return True

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is inspect._empty:
            return cls(annotation)
        return None


@attrs.frozen(slots=True)
class Parameter:
    python_parameter: inspect.Parameter
    name: str
    typ: WrappedType
    kind: ParameterKind = field(kw_only=True)
    default: Any = field(kw_only=True, default=inspect._empty)

    @classmethod
    def empty_parameters(cls) -> Iterable[Self]:
        python_parameters = (
            inspect.Parameter("args", inspect.Parameter.VAR_POSITIONAL),
            inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD),
        )
        return (cls.from_parameter(parameter) for parameter in python_parameters)

    @classmethod
    def from_parameters(cls, parameters: Iterable[inspect.Parameter]) -> Iterator[Self]:
        return map(cls.from_parameter, parameters)

    @classmethod
    def from_parameter(cls, parameter: inspect.Parameter) -> Self:
        return cls(
            parameter,
            name=parameter.name,
            typ=WrappedType.validate(parameter.annotation),
            kind=parameter.kind,
            default=parameter.default,
        )

    def invalid_default_argument(self) -> InvalidDefaultArgument | None:
        if self.check(self.default):
            return None
        return InvalidDefaultArgument(self.python_parameter, self.default)

    def invalid_argument(self, argument: object) -> InvalidArgument | None:
        if self.check(argument):
            return None
        return InvalidArgument(self.python_parameter, argument)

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


@attrs.frozen(slots=True)
class ReturnAnnotation:
    typ: WrappedType

    @classmethod
    def empty_annotation(cls) -> Self:
        return cls(EmptyAnnotation())

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self:
        return cls(WrappedType.validate(annotation))

    def invalid_return_value(self, ret: object) -> InvalidReturnValue | None:
        if self.typ.check(ret):
            return None
        return InvalidReturnValue(self.typ.python_type, ret)


@attrs.frozen(slots=True)
class ParameterBinding:
    parameter: Parameter
    argument: object

    def invalid_argument(self) -> InvalidArgument | None:
        return self.parameter.invalid_argument(self.argument)


@attrs.frozen(slots=True)
class FunctionBinding:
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


@attrs.frozen(slots=True)
class Signature:
    python_function: types.FunctionType
    python_signature: inspect.Signature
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
        signature = inspect.signature(f)
        parameters = {
            parameter.name: parameter
            for parameter in (
                Parameter.empty_parameters()
                if ignore_parameters
                else Parameter.from_parameters(signature.parameters.values())
            )
        }
        return_annotation = (
            ReturnAnnotation.empty_annotation()
            if ignore_return
            else ReturnAnnotation.from_annotation(signature.return_annotation)
        )
        return cls(f, signature, parameters, return_annotation)  # mypy: ignore[arg-type]

    def validate_default_arguments(self) -> None:
        invalid_arguments = [
            default_argument
            for parameter in self.parameters.values()
            if (default_argument := parameter.invalid_default_argument()) is not None
        ]
        if invalid_arguments:
            raise FunctionDefaultArgumentsTypeCheckingError(
                self.function_with_signature, invalid_arguments
            )

    def validate_arguments(self, args: tuple[object, ...], kwargs: Mapping[str, object]) -> None:
        function_binding = self.bind(args, kwargs)
        invalid_arguments = [
            invalid_argument
            for argument_binding in function_binding
            if (invalid_argument := argument_binding.invalid_argument()) is not None
        ]
        if invalid_arguments:
            raise FunctionArgumentsTypeCheckingError(
                self.function_with_signature, invalid_arguments
            )

    def bind(self, args: tuple[object, ...], kwargs: Mapping[str, object]) -> FunctionBinding:
        try:
            binding = self.python_signature.bind(*args, **kwargs)
            binding.apply_defaults()
        except TypeError as e:
            raise FunctionBindingError(self.function_with_signature, e) from e

        return FunctionBinding.from_binding(binding, self.parameters)

    def validate_return_value(self, ret: object) -> None:
        invalid_return_value = self.return_annotation.invalid_return_value(ret)
        if invalid_return_value is not None:
            raise FunctionReturnTypeCheckingError(
                self.function_with_signature, invalid_return_value
            )

    @property
    def function_with_signature(self) -> FunctionWithSignature:
        return FunctionWithSignature(
            self.python_function,  # mypy: ignore[arg-type]
            self.python_signature,
        )
