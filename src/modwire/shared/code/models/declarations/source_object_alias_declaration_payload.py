from typing import Literal

from ..immutable_code_value import ImmutableCodeValue
from .source_declaration_payload_kind import SourceDeclarationPayloadKind


class SourceObjectAliasDeclarationPayload(ImmutableCodeValue):
    kind: Literal[SourceDeclarationPayloadKind.OBJECT_ALIAS]
