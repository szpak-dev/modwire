from enum import StrEnum


class SourceDeclarationPayloadKind(StrEnum):
    ORDINARY = "ordinary"
    ALIAS = "alias"
    OBJECT_ALIAS = "object_alias"
    SIGNATURE_ALIAS = "signature_alias"
