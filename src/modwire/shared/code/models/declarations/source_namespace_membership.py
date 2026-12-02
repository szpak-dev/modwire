from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from .source_namespace_membership_kind import SourceNamespaceMembershipKind
from .source_resolved_target import SourceResolvedTarget
from .source_unresolved_target import SourceUnresolvedTarget


class SourceNamespaceMembership(ImmutableCodeValue):
    kind: Literal[SourceNamespaceMembershipKind.MEMBER] = Field(
        default=SourceNamespaceMembershipKind.MEMBER, description="Discriminator identifying the represented variant."
    )
    namespace_reference: str = Field(
        min_length=1, description="Authored namespace name associated with the declaration."
    )
    target: Annotated[
        Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind")], ValueReference()
    ] = Field(description="Observed target or its explicit resolution state.")
