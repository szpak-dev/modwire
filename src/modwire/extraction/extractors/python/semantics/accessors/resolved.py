from dataclasses import dataclass, field

from .kind import PythonAccessorKind
from .relation import PythonAccessorRelation


@dataclass(frozen=True)
class PythonResolvedAccessor:
    relation_kind: PythonAccessorRelation
    kind: PythonAccessorKind = field(default=PythonAccessorKind.RESOLVED, init=False)
