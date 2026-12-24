# mypy: disable-error-code="return"


from .utils import TypeAnnotation
from .wrapped_types import WrappedType


def check_type(typ: TypeAnnotation, obj: object, /) -> bool:
    wrapped_type = WrappedType.validate(typ)
    return wrapped_type.check(obj)
