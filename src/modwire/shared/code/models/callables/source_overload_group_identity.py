from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ....values.models.value_reference import ValueReference
from ..declarations.source_placement import SourcePlacement
from ..immutable_code_value import ImmutableCodeValue
from ..sources.identity import FileId
from .source_callable_kind import SourceCallableKind
from .source_overload_membership_kind import SourceOverloadMembershipKind


class SourceOverloadGroupIdentity(ImmutableCodeValue):
    membership_kind: Literal[SourceOverloadMembershipKind.GROUP]
    source_id: Annotated[FileId, StringReference()]
    content_digest: Annotated[str, StringReference(), Field(pattern=r"^[0-9a-f]{64}$")]
    placement: Annotated[SourcePlacement, ValueReference()]
    name: Annotated[str, StringReference(), Field(min_length=1)]
    callable_kind: SourceCallableKind
