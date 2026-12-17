from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..declarations.declaration_identity import DeclarationIdentity
from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceEnumMemberTypeForm(ImmutableCodeValue):
    kind: Literal[SourceTypeKind.ENUM_MEMBER] = Field(description="A type argument referring to a proven enum member.")
    owner_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Owning enum declaration."
    )
    member_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Referenced member declaration."
    )
