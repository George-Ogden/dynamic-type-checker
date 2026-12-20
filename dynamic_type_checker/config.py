from dataclasses import dataclass
from typing import Final, Literal

type UnknownTypeBehaviour = Literal["allow", "disallow", "raise"]


@dataclass(kw_only=True, slots=True)
class TypeCheckingConfig:
    unknown_type_behaviour: UnknownTypeBehaviour = "raise"


CONFIG: Final[TypeCheckingConfig] = TypeCheckingConfig()
