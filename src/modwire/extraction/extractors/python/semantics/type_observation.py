from dataclasses import dataclass
from functools import cached_property

from .....shared.code.models.declarations.source_modifier_kind import SourceModifierKind
from .....shared.code.models.source_types.limitation import SourceTypeLimitation
from .....shared.code.models.source_types.node import SourceTypeNode
from .....shared.code.models.source_types.observation import SourceTypeObservation


@dataclass(frozen=True)
class PythonTypeObservation:
    root: SourceTypeNode
    limitations: tuple[SourceTypeLimitation, ...]
    is_optional: bool
    modifiers: tuple[SourceModifierKind, ...]
    is_class_variable: bool

    @cached_property
    def type(self) -> SourceTypeObservation:
        return SourceTypeObservation(root=self.root, limitations=self.limitations)
