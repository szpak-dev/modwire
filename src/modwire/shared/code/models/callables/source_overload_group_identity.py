from typing import Annotated, Literal

from pydantic import Field

from ....values.models.string_reference import StringReference
from ....values.models.value_reference import ValueReference
from ..declarations.source_placement import SourcePlacement
from ..immutable_code_value import ImmutableCodeValue
from ..sources.file_id import FileId
from .source_callable_kind import SourceCallableKind
from .source_overload_membership_kind import SourceOverloadMembershipKind


class SourceOverloadGroupIdentity(ImmutableCodeValue):
    membership_kind: Literal[SourceOverloadMembershipKind.GROUP] = Field(
        description="Whether the callable stands alone or belongs to an overload group."
    )
    source_id: Annotated[FileId, StringReference()] = Field(description="Canonical identity of the source file.")
    content_digest: Annotated[str, StringReference(), Field(pattern=r"^[0-9a-f]{64}$")] = Field(
        description="SHA-256 digest of the exact source content."
    )
    placement: Annotated[SourcePlacement, ValueReference()] = Field(
        description="Lexical scope and namespace membership of this observation."
    )
    name: Annotated[str, StringReference(), Field(min_length=1)] = Field(description="Name observed in the source.")
    callable_kind: SourceCallableKind = Field(description="Language-neutral callable category.")
