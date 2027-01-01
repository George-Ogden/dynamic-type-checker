from collections.abc import Callable
import functools
import inspect
import typing
from typing import Protocol, Self, runtime_checkable

import attrs
import typing_extensions
import wrapt

from ..errors.protocol import ProtocolIsInstanceCheckError
from ..utils import TypeAnnotation
from .callable import CallableType
from .overload import OverloadedFunctionType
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
    def protocol_attrs(self) -> frozenset[str]:
        return typing_extensions.get_protocol_members(self.protocol)

    @functools.cached_property
    def _attr_definition_classes(self) -> dict[str, type]:
        """The base protocol that defines each attribute of the current protocol."""
        return {
            name: base_cls
            for (name, kind, base_cls, _) in inspect.classify_class_attrs(self.protocol)
        }

    @functools.cache  # ruff: ignore[cached-instance-method]
    def _wrapped_type[T](self, typ: type[T]) -> type[T]:
        return type(
            self.protocol.__name__,
            (ProtocolTypeCheckingProxy,),
            {
                method_name: self._wrapped_method(typ, method_name)
                for method_name in self.protocol_attrs
            },
        )  # ty: ignore[invalid-explicit-return]

    def _wrapped_method(self, typ: type, method_name: str) -> Callable:
        callable_type = self._method_type(method_name)
        method = inspect.getattr_static(typ, method_name)

        if method_name == "__call__":

            @functools.wraps(method)
            def call_method(
                self: ProtocolTypeCheckingProxy, *args: object, **kwargs: object
            ) -> None:
                return self.__wrapped__(*args, **kwargs)

            method = call_method

        return callable_type.wrap(method)

    def _method_type(self, method_name: str) -> CallableType:
        protocol_base = self._attr_definition_classes[method_name]
        f = inspect.getattr_static(protocol_base, method_name)
        f = getattr(f, "__func__", f)

        if f is typing._overload_dummy:  # mypy: ignore[attr-defined]  # ty: ignore[missing-attribute]
            # Handle the case where overloads are defined without a fallback.
            return OverloadedFunctionType.from_name(
                protocol_base.__module__,
                f"{protocol_base.__qualname__}.{method_name}",
                allow_subtyping=True,
            )
        return CallableType.from_callable(f, allow_subtyping=True)

    def check(self, obj: object) -> bool:
        raise NotImplementedError()

    @classmethod
    def from_annotation(cls, annotation: TypeAnnotation) -> Self | None:
        if isinstance(annotation, type) and typing_extensions.is_protocol(annotation):
            # Create a new protocol to avoid modifying the original one.
            protocol = runtime_checkable(
                type(
                    annotation.__name__,
                    (annotation, Protocol),
                    dict(
                        __module__=annotation.__module__,
                        __qualname__=annotation.__qualname__,
                        __doc__=annotation.__doc__,
                    ),
                )
            )
            return cls(protocol)
        return None

    def wrap[T](self, obj: T, /) -> T:
        typ = type(obj)
        if not issubclass(typ, self.protocol) or not all(
            callable(getattr(obj, name)) for name in self.protocol_attrs
        ):
            raise ProtocolIsInstanceCheckError(self, obj)

        if obj is None:
            # If we get `None`, the protocol must be empty.
            # `... is None` is such a common idiom that this avoids breaking.
            return obj

        return self._wrapped_type(typ)(obj)  # mypy: ignore[arg-type]
