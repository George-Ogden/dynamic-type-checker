import typing
from typing import Self

import attrs

from ..errors import MalformedTypeError
from ..errors.malformed_type import CyclicTypeError
from ..type_alias_graph import TypeAliasGraph
from ..utils import TypeAnnotation
from .wrapped import WrappedType


@attrs.frozen(slots=True, repr=True, str=False)
class TypeAliasType(WrappedType):
    wrapped_type: WrappedType

    def check(self, obj: object) -> bool:
        return self.wrapped_type.check(obj)

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if annotation is typing.TypeAliasType:
            raise MalformedTypeError(annotation)
        if isinstance(annotation, typing.TypeAliasType):
            if (cycle := TypeAliasGraph.find_cycle(annotation)) is not None:
                raise CyclicTypeError(annotation, cycle)
            return cls(annotation, WrappedType.validate(annotation.__value__))
        return None
