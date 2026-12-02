from typing import Annotated

from pydantic import Field
from pydantic.dataclasses import dataclass

from ....values.models.string_reference import StringReference
from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from ..source_types.observation import SourceTypeObservation
from .declaration_identity import DeclarationIdentity
from .source_declaration_relation_kind import SourceDeclarationRelationKind
from .source_resolved_target import SourceResolvedTarget
from .source_unresolved_target import SourceUnresolvedTarget


@dataclass(slots=True, kw_only=True, config=ValueModel.model_config)
class SourceDeclarationRelation:
    """Observed typed relation between source declarations."""

    source_declaration_id: Annotated[DeclarationIdentity, ValueReference()] = Field(
        description="Identity of the declaration from which the relation originates."
    )
    kind: SourceDeclarationRelationKind = Field(description="Discriminator identifying the represented variant.")
    target_type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed type expression describing the relation target."
    )
    target_reference: Annotated[str, StringReference(), Field(min_length=1)] = Field(
        description="Authored reference to the target."
    )
    target: Annotated[
        Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind")], ValueReference()
    ] = Field(description="Observed target or its explicit resolution state.")
