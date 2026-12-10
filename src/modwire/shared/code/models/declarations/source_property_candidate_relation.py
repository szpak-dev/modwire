from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from ..inventories.inventory_source_location import InventorySourceLocation
from .declaration_identity import DeclarationIdentity
from .source_member_relation_kind import SourceMemberRelationKind
from .source_unresolved_reason import SourceUnresolvedReason


class SourcePropertyCandidateRelation(ImmutableCodeValue):
    kind: Literal[SourceMemberRelationKind.PROPERTY_CANDIDATE] = Field(
        description="Discriminator identifying unresolved property-candidate evidence."
    )
    source_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the authored method or directly nested declaration with uncertain property semantics."
    )
    owner_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the declaration whose property inventory contains this candidate."
    )
    source_location: InventorySourceLocation = Field(
        description="Source span requiring incomplete property coverage within the candidate's owner."
    )
    reason: SourceUnresolvedReason = Field(description="Reason the candidate's property semantics remain unresolved.")
