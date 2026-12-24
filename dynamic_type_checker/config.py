from typing import Final, Literal

import attrs

type UnknownTypeBehaviour = Literal["allow", "disallow", "raise"]


@attrs.define(kw_only=True, slots=True)
class TypeCheckingConfig:
    unknown_type_behaviour: UnknownTypeBehaviour = "raise"


CONFIG: Final[TypeCheckingConfig] = TypeCheckingConfig()
