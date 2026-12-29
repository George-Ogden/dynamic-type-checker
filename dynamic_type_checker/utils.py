from collections.abc import Callable, Generator, Iterator
from inspect import formatannotation
import itertools
import types
import typing
from typing import Any, TypeGuard, overload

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


class prevent_cycles[*P, R]:  # ruff: ignore[non-camel-case-class-name]
    def __init__(self, f: Callable[[*P, TypeAnnotation], R], /) -> None:
        self._f = f
        self._history: list[TypeAnnotation] = []

    @overload
    def __call__(self, *args: *tuple[*P, TypeAnnotation]) -> R: ...

    @overload
    def __call__(self, annotation: TypeAnnotation) -> R:
        # This overload is wrong, but mypy can't handle the original signature with @classvar.
        # The pattern is so common and don't want to mypy-ignore every call site.
        ...

    def __call__(self, *args: *tuple[*P, TypeAnnotation]) -> R:  # mypy: ignore[misc]
        *_, annotation = args
        self._validate_cycle_free(annotation)
        self._history.append(annotation)
        try:
            return self._f(*args)
        finally:
            last_annotation = self._history.pop()
            assert last_annotation is annotation

    def _validate_cycle_free(self, annotation: TypeAnnotation) -> None:
        cycle = tuple(self._find_cycle(annotation))
        if cycle:
            from .errors.malformed_type import CyclicTypeError

            raise CyclicTypeError(annotation, cycle)

    def _find_cycle(self, annotation: TypeAnnotation) -> Generator[TypeAnnotation]:
        """Find a cycle with the current annotation and any other type aliases."""
        history = iter(self._history)
        for item in history:
            if item is annotation:
                yield item
                break
        else:
            return
        for item in history:
            if isinstance(item, typing.TypeAliasType):
                yield item


_Missing = sentinel("_Missing")
