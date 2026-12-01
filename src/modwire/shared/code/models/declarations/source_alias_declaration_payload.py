from typing import Annotated, Literal

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from ..source_types.observation import SourceTypeObservation
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceAliasDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.ALIAS]
    target: Annotated[SourceTypeObservation, ValueReference()]
