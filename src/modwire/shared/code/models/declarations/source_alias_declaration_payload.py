from typing import Annotated, Literal

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from ..source_types.observation import SourceTypeObservation
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceAliasDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.ALIAS] = Field(
        description="Discriminator identifying the represented variant."
    )
    target: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed type expression named by this alias."
    )
