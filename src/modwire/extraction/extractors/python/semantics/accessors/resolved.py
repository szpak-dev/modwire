from dataclasses import dataclass
from typing import Literal

from ......shared.code.models.declarations.source_member_relation_kind import SourceMemberRelationKind
from .kind import PythonAccessorKind


@dataclass(frozen=True)
class PythonResolvedAccessor:
    relation_kind: Literal[SourceMemberRelationKind.GETTER_OF, SourceMemberRelationKind.SETTER_OF]
    kind: Literal[PythonAccessorKind.RESOLVED] = PythonAccessorKind.RESOLVED
