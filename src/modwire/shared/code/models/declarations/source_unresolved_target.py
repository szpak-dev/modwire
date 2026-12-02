from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_binding_kind import SourceBindingKind
from .source_unresolved_reason import SourceUnresolvedReason


class SourceUnresolvedTarget(ImmutableCodeValue):
    kind: Literal[SourceBindingKind.UNRESOLVED] = Field(
        default=SourceBindingKind.UNRESOLVED, description="Discriminator identifying the represented variant."
    )
    reason: SourceUnresolvedReason = Field(description="Reason for the reported limitation or unresolved state.")
