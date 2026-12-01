from dataclasses import dataclass
from functools import cached_property

from .....shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from .....shared.code.models.source_types.limitation import SourceTypeLimitation
from .....shared.code.models.source_types.node import SourceTypeNode
from .....shared.code.models.source_types.observation import SourceTypeObservation
from .type_limitation import PythonTypeLimitation


@dataclass(frozen=True)
class PythonTypeObservation:
    root: SourceTypeNode
    limitations: tuple[PythonTypeLimitation, ...]
    is_optional: bool
    modifiers: tuple[SourceModifierKind, ...]
    is_class_variable: bool
    limitation_children: tuple[tuple[int, "PythonTypeObservation"], ...] = ()

    @cached_property
    def type(self) -> SourceTypeObservation:
        if not self.limitations and not self.limitation_children:
            return SourceTypeObservation(root=self.root, limitations=())
        limitations: list[SourceTypeLimitation] = []
        pending: list[tuple[PythonTypeObservation, tuple[int, ...]]] = [(self, ())]
        while pending:
            observation, path = pending.pop()
            for limitation in observation.limitations:
                limitations.append(
                    SourceTypeLimitation(
                        node_path=path,
                        reason=limitation.reason,
                        location=limitation.location,
                        syntax=limitation.syntax,
                    )
                )
            pending.extend((child, (*path, index)) for index, child in reversed(observation.limitation_children))
        return SourceTypeObservation(root=self.root, limitations=tuple(limitations))
