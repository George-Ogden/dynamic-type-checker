from typing import Final, Literal

import attrs

type UnknownTypeBehavior = Literal["allow", "disallow", "raise"]


@attrs.define(kw_only=True, slots=True)
class TypeCheckingConfig:
    unknown_type_behavior: UnknownTypeBehavior = "raise"


CONFIG: Final[TypeCheckingConfig] = TypeCheckingConfig()
