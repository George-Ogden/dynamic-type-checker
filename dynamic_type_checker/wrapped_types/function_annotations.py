from collections.abc import Iterable, Iterator
import inspect
from typing import Any, Literal, Self, TypeGuard

from attr import field
import attrs

from ..errors.function_checking import InvalidDefaultArgument, InvalidReturnValue
from ..utils import TypeAnnotation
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

    def check(self, obj: object) -> TypeGuard[object]:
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

    @classmethod
    def unchecked_raw(cls) -> tuple[inspect.Parameter, ...]:
        return (
            inspect.Parameter("args", inspect.Parameter.VAR_POSITIONAL),
            inspect.Parameter("kwargs", inspect.Parameter.VAR_KEYWORD),
        )

    @classmethod
    def unchecked(cls) -> Iterable[Self]:
        """Parameters that will allow all arguments."""
        return cls.from_parameters(cls.unchecked_raw())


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

    @classmethod
    def unchecked_raw(cls) -> type[inspect._empty]:
        return inspect._empty

    @classmethod
    def unchecked(cls) -> Self:
        """Return an unchecked return annotation."""
        return cls.from_annotation(cls.unchecked_raw())
