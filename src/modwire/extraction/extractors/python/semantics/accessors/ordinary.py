from dataclasses import dataclass
from typing import Literal

from .kind import PythonAccessorKind


@dataclass(frozen=True)
class PythonOrdinaryMethod:
    kind: Literal[PythonAccessorKind.ORDINARY] = PythonAccessorKind.ORDINARY
