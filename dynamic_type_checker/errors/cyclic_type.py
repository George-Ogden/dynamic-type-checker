from collections.abc import Callable, Collection, Generator, Iterable
import typing
from typing import overload

import typing_extensions

from ..utils import TypeAnnotation, quote_type
from .malformed_type import MalformedTypeError


class CyclicTypeError(MalformedTypeError):
    def __init__(self, typ: TypeAnnotation, cycle: Collection[TypeAnnotation]) -> None:
        self.cycle = cycle
        assert len(self.cycle) > 0

    def __str__(self) -> str:
        try:
            return self.recursive_alias_msg()
        except ValueError:
            return self._mutually_recursive_aliases_msg()

    def recursive_alias_msg(self) -> str:
        [typ] = self.cycle
        return f"The type alias {quote_type(typ)} is defined in terms of itself."

    def _mutually_recursive_aliases_msg(self) -> str:
        return f"The types {self.list_types(self.cycle)} are defined in terms of each other."

    @classmethod
    def list_types(cls, aliases: Iterable[TypeAnnotation]) -> str:
        [*first_types, last_type] = aliases
        return f"{str.join(', ', map(quote_type, first_types))} and {quote_type(last_type)}"


class prevent_cycles[*P, R]:  # ruff: ignore[non-camel-case-class-name]
    def __init__(self, f: Callable[[*P, TypeAnnotation], R], /) -> None:
        self._f = f
        self._root_path: list[TypeAnnotation] = []

    @overload
    def __call__(self, *args: *tuple[*P, TypeAnnotation]) -> R: ...

    @overload
    def __call__(self, annotation: TypeAnnotation) -> R:
        # This overload is wrong, but mypy can't handle the original signature with @classmethod.
        # The pattern is so common and don't want to mypy-ignore every call site.
        ...

    def __call__(self, *args: *tuple[*P, TypeAnnotation]) -> R:  # mypy: ignore[misc]
        *_, annotation = args
        self._validate_no_cycle(annotation)
        self._root_path.append(annotation)
        try:
            return self._f(*args)
        finally:
            last_annotation = self._root_path.pop()
            assert last_annotation is annotation

    def _validate_no_cycle(self, annotation: TypeAnnotation) -> None:
        cycle = tuple(self._find_cycle(annotation))
        if cycle:
            raise CyclicTypeError(annotation, cycle)

    def _find_cycle(self, annotation: TypeAnnotation) -> Generator[TypeAnnotation]:
        """Find a cycle with the current annotation and any other type aliases or variables."""
        path = iter(self._root_path)
        for item in path:
            if item is annotation:
                yield item
                break
        else:
            return

        for item in path:
            if isinstance(
                item,
                (
                    typing.TypeAliasType,
                    typing_extensions.TypeAliasType,
                    typing.TypeVar,
                    typing_extensions.TypeVar,
                ),
            ):
                yield item
