from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_namespace_membership_kind import SourceNamespaceMembershipKind


class SourceNoNamespace(ImmutableCodeValue):
    kind: Literal[SourceNamespaceMembershipKind.NONE] = Field(
        default=SourceNamespaceMembershipKind.NONE, description="Discriminator identifying the represented variant."
    )
