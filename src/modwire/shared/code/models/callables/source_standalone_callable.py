from typing import Literal

from pydantic import Field

from ..immutable_code_value import ImmutableCodeValue
from .source_overload_membership_kind import SourceOverloadMembershipKind


class SourceStandaloneCallable(ImmutableCodeValue):
    membership_kind: Literal[SourceOverloadMembershipKind.STANDALONE] = Field(
        description="Whether the callable stands alone or belongs to an overload group."
    )
