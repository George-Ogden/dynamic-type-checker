from typing import Annotated, Any, Literal

from inline_snapshot import snapshot
import pytest

from .errors import MalformedTypeError
from .strict_cast import StrictCastError, strict_cast
from .test_utils import InvalidLiteral


@pytest.mark.parametrize(
    "typ, obj, succeeds",
    [
        (bool, True, True),
        (float, 1.0, True),
        (float, "str", False),
        (bool, 10, False),
        (object, type, True),
        (None, 2, False),
        (None, None, True),
        (Literal[5, 10], 5, True),
        (Literal[5, 10], 15, False),
    ],
)
def test_strict_cast(typ: Any, obj: object, succeeds: bool) -> None:
    if succeeds:
        assert strict_cast(typ, obj) is obj
    else:
        with pytest.raises(StrictCastError) as e:
            strict_cast(typ, obj)
        assert e.value.typ is typ
        assert e.value.obj is obj
        str(e.value)


@pytest.mark.typed
def test_strict_cast_invalid_type() -> None:
    with pytest.raises(MalformedTypeError):
        strict_cast(InvalidLiteral, 5)


@pytest.mark.typed
def test_strict_cast_unsupported_type() -> None:
    with pytest.raises(NotImplementedError):
        strict_cast(Annotated[str, "extra information"], "yes")


@pytest.mark.parametrize(
    "typ, obj, error_msg",
    [
        (float, "str", snapshot("'str' is not an instance of 'float'.")),
        (bool, 10, snapshot("10 is not an instance of 'bool'.")),
        (list, (), snapshot("() is not an instance of 'list'.")),
        (tuple, [], snapshot("[] is not an instance of 'tuple'.")),
        (int, 1.5, snapshot("1.5 is not an instance of 'int'.")),
        (None, None, snapshot("None is not an instance of 'None'.")),
    ],
)
def test_generate_type_error(typ: Any, obj: object, error_msg: str) -> None:
    error = StrictCastError(typ, obj)
    assert isinstance(error, TypeError)
    assert str(error) == error_msg
