from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from .declaration_identity import DeclarationIdentity
from .source_member_relation_kind import SourceMemberRelationKind
from .source_resolved_target import SourceResolvedTarget
from .source_unresolved_target import SourceUnresolvedTarget


class SourceMemberRelation(ImmutableCodeValue):
    source_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the declaration from which the relation originates."
    )
    kind: Literal[SourceMemberRelationKind.GETTER_OF, SourceMemberRelationKind.SETTER_OF] = Field(
        description="Accessor relationship from a method to an observed or unresolved property."
    )
    target: Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind"), ValueReference()] = (
        Field(description="Observed target or its explicit resolution state.")
    )
