from __future__ import annotations

import typing


class RecursiveNamedTuple(typing.NamedTuple):
    value: RecursiveNamedTuple | None
