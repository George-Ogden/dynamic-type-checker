from collections.abc import Collection, Iterable
import typing
from typing import Any, TypeAliasType

from ..utils import TypeAnnotation, quote_type, quote_value
from .base import DynamicTypeCheckingError


class MalformedTypeError(DynamicTypeCheckingError):
    def __init__(self, annotation: TypeAnnotation) -> None:
        self.annotation = annotation

    @classmethod
    def requires_arguments_msg(cls, typ: TypeAnnotation) -> str:
        return f"{quote_type(typ)} requires type arguments."


class NestedMalformedTypeError(MalformedTypeError):
    def __init__(self, annotation: TypeAnnotation, nested_error: MalformedTypeError) -> None:
        super().__init__(annotation)
        assert not isinstance(nested_error, NestedMalformedTypeError)
        self.error = nested_error

    def __str__(self) -> str:
        if (
            isinstance(self.error, ExplicitlyDisallowedTypeError)
            and self.error.annotation is self.annotation
        ):
            return str(self.error)
        return f"{quote_type(self.annotation)} is not a valid type. {self.error}"


class MissingTypeArgumentsError(MalformedTypeError):
    def __str__(self) -> str:
        return f"{quote_type(self.annotation)} requires type arguments."


class CyclicTypeError(MalformedTypeError):
    def __init__(self, typ: TypeAnnotation, cycle: Collection[TypeAliasType]) -> None:
        self.cycle = cycle

    def __str__(self) -> str:
        assert len(self.cycle) > 0
        try:
            return self.recursive_alias_msg()
        except ValueError:
            return self._mutually_recursive_aliases_msg()

    def recursive_alias_msg(self) -> str:
        [typ] = self.cycle
        return f"The type alias {quote_type(typ)} is defined in terms of itself."

    def _mutually_recursive_aliases_msg(self) -> str:
        return f"The types {self.list_aliases(self.cycle)} are defined in terms of each other."

    @classmethod
    def list_aliases(cls, aliases: Iterable[TypeAliasType]) -> str:
        [*first_types, last_type] = aliases
        return f"{str.join(', ', map(quote_type, first_types))} and {quote_type(last_type)}"


class InvalidLiteralValueError(MalformedTypeError):
    def __init__(self, value: Any) -> None:
        self.value = value

    def __str__(self) -> str:
        return f"{quote_type(typing.Literal)} types may only contain primitive values, enum values, nested literals or aliases to literal types (got {quote_value(self.value)}.)"


class ExplicitlyDisallowedTypeError(MalformedTypeError):
    def __init__(self, annotation: TypeAnnotation) -> None:
        super().__init__(annotation)

    def __str__(self) -> str:
        return f"{quote_type(self.annotation)} is not a valid type."
