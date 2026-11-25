from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_overload_membership_kind import SourceOverloadMembershipKind


class SourceStandaloneCallable(ImmutableCodeValue):
    membership_kind: Literal[SourceOverloadMembershipKind.STANDALONE]
