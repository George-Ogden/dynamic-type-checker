import functools
import types
from typing import Any, Protocol, Self, runtime_checkable

import attrs
import typing_extensions
import wrapt

from ..errors.protocol import ProtocolIsInstanceCheckError
from ..utils import TypeAnnotation
from ..wrapped_types import TypeType
from .signature import Signature
from .wrapped import WrappedType


class ProtocolTypeCheckingProxy(wrapt.AutoObjectProxy):
    def __repr__(self) -> str:
        return self.__wrapped__.__repr__()


@attrs.frozen(slots=True, repr=True, str=False)
class ProtocolType(WrappedType):
    python_type: type[Protocol]  # mypy: ignore[valid-type]  # ty: ignore[invalid-type-form]

    @property
    def protocol(self) -> type[Protocol]:  # mypy: ignore[valid-type]  # ty: ignore[invalid-type-form]
        return self.python_type

    @property
    def protocol_attrs(self) -> tuple[str, ...]:
        return self.protocol.__protocol_attrs__  # mypy: ignore[attr-defined]

    @functools.cached_property
    def _wrapped_type[T](self) -> type[T]:
        return type(
            self.protocol.__name__,
            (ProtocolTypeCheckingProxy,),
            {method_name: self._wrapped_method(method_name) for method_name in self.protocol_attrs},
        )  # ty: ignore[invalid-explicit-return]

    def _wrapped_method(self, method_name: str) -> types.FunctionType:

        def method_wrapper(self: ProtocolTypeCheckingProxy, *args: Any, **kwargs: Any) -> Any:
            return getattr(self.__wrapped__, method_name)(*args, **kwargs)

        signature = Signature.from_function(
            getattr(self.protocol, method_name), allow_subtyping=True
        )
        return signature.wrap(method_wrapper)  # mypy: ignore[arg-type]

    def check(self, obj: object) -> bool:
        raise NotImplementedError()

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, type) and typing_extensions.is_protocol(annotation):
            # Create a new protocol to avoid modifying the original one.
            protocol = runtime_checkable(type(annotation.__name__, (annotation, Protocol), {}))
            return cls(protocol)
        return None

    def wrap[T](self, obj: T, /) -> T:
        if not TypeType(self.python_type).check(obj) or not all(
            callable(getattr(obj, name)) for name in self.protocol_attrs
        ):
            raise ProtocolIsInstanceCheckError(self, obj)

        if obj is None:
            # If we get `None`, the protocol must be empty.
            # `... is None` is such a common idiom that this avoids breaking.
            return obj

        return self._wrapped_type(obj)  # mypy: ignore[call-arg,return-value]
