from contextvars import ContextVar
from typing import Annotated, ClassVar, Literal, Self

from pydantic import Field, model_validator

from ....values.models.value_reference import ValueReference
from ..declarations.declaration_identity import DeclarationIdentity
from ..immutable_code_value import ImmutableCodeValue
from .kind import SourceTypeKind


class SourceEnumMemberTypeForm(ImmutableCodeValue):
    decoding_references: ClassVar[ContextVar[set[tuple[DeclarationIdentity, DeclarationIdentity]]]] = ContextVar(
        "modwire_decoding_enum_member_references"
    )
    kind: Literal[SourceTypeKind.ENUM_MEMBER] = Field(description="A type argument referring to a proven enum member.")
    owner_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Owning enum declaration."
    )
    member_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Referenced member declaration."
    )

    @model_validator(mode="after")
    def record_decoded_reference(self) -> Self:
        references = self.decoding_references.get(None)
        if references is not None:
            references.add((self.owner_declaration_id, self.member_declaration_id))
        return self
