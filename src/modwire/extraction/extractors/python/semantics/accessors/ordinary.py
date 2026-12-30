from dataclasses import dataclass, field

from .kind import PythonAccessorKind


@dataclass(frozen=True)
class PythonOrdinaryMethod:
    kind: PythonAccessorKind = field(default=PythonAccessorKind.ORDINARY, init=False)
