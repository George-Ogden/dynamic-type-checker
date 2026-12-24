# mypy: disable-error-code="return"

from .utils import TypeAnnotation
from .wrapped_types import WrappedType


def validate_type(typ: TypeAnnotation) -> None:
    WrappedType.validate(typ)
