from typing import Annotated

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
    kind: SourceMemberRelationKind = Field(
        description="Accessor relationship or an unresolved property candidate retained as method evidence."
    )
    target: Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind"), ValueReference()] = (
        Field(description="Observed target or its explicit resolution state.")
    )
