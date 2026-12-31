from collections.abc import Iterator, Mapping, Sequence
from inspect import formatannotation
import itertools
import types
import typing
from typing import Any, Self, TypeGuard

import attrs
from attrs import field
from frozendict import frozendict
from typing_extensions import TypeForm, sentinel

type TypeAnnotation = (
    type
    | typing._SpecialForm
    | typing.TypeAliasType
    | types.UnionType
    | typing.TypeVar
    | TypeForm
    | None
)


@attrs.frozen(slots=True, repr=True, str=False)
class FunctionArguments:
    args: tuple[object, ...] = field(converter=tuple, factory=tuple)
    kwargs: frozendict[str, object] = field(converter=frozendict, factory=frozendict)

    @classmethod
    def from_wrapt_arguments(
        cls, instance: object | None, args: Sequence[object], kwargs: Mapping[str, object]
    ) -> Self:
        if instance is not None:
            args = (instance, *args)
        return cls(args, kwargs)  # mypy: ignore[arg-type]

    def __str__(self) -> str:
        return f"({str.join(', ', self._format_components())})"

    def _format_components(self) -> Iterator[str]:
        return itertools.chain(self._format_args(), self._format_kwargs())

    def _format_args(self) -> Iterator[str]:
        return map(repr, self.args)

    def _format_kwargs(self) -> Iterator[str]:
        return (f"{name}={value!r}" for name, value in self.kwargs.items())


def is_in[T](item: Any, container: tuple[T, ...]) -> TypeGuard[T]:
    """Check whether an item is in a container using `is` instead of `==`."""
    return any(item is element for element in container)


def quote(item: object, /) -> str:
    return f"`{item}`"


def format_type(typ: TypeAnnotation, /) -> str:
    if typ is ...:  # mypy: ignore[comparison-overlap]
        return "..."  # mypy: ignore[unreachable]
    return formatannotation(typ)


def quote_type(typ: TypeAnnotation, /) -> str:
    return quote(format_type(typ))


def format_value(value: object, /) -> str:
    return repr(value)


def quote_value(value: object, /) -> str:
    return quote(format_value(value))


_Missing = sentinel("_Missing")
