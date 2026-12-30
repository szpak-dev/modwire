from dataclasses import dataclass, field

from ......shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from .kind import PythonAccessorKind


@dataclass(frozen=True)
class PythonUnresolvedAccessor:
    reason: SourceUnresolvedReason
    kind: PythonAccessorKind = field(default=PythonAccessorKind.UNRESOLVED, init=False)
