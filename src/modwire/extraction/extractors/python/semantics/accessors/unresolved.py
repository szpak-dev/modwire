from dataclasses import dataclass
from typing import Literal

from ......shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from .kind import PythonAccessorKind


@dataclass(frozen=True)
class PythonUnresolvedAccessor:
    reason: SourceUnresolvedReason
    kind: Literal[PythonAccessorKind.UNRESOLVED] = PythonAccessorKind.UNRESOLVED
