import typing
from typing import Final, Literal

import attrs
from attrs import field, validators

type UnknownTypeBehavior = Literal["allow", "disallow", "raise"]


@attrs.define(kw_only=True, slots=True)
class TypeCheckingConfig:
    unknown_type_behavior: UnknownTypeBehavior = field(
        default="raise", validator=validators.in_(typing.get_args(UnknownTypeBehavior.__value__))
    )


CONFIG: Final[TypeCheckingConfig] = TypeCheckingConfig()
