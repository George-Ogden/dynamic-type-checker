from __future__ import annotations

from typing import TYPE_CHECKING

from .base import DynamicTypeCheckingError

if TYPE_CHECKING:
    from ..wrapped_types.protocol import ProtocolType


class ProtocolTypeCheckingError(DynamicTypeCheckingError):
    def __init__(self, protocol: ProtocolType, instance: object) -> None:
        self.protocol = protocol
        self.instance = instance

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, type(self))
            and self.protocol == other.protocol
            and self.instance == other.instance
        )


class ProtocolIsInstanceCheckError(ProtocolTypeCheckingError): ...
