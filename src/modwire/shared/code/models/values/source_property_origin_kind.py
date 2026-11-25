from enum import StrEnum


class SourcePropertyOriginKind(StrEnum):
    FIELD = "field"
    INSTANCE_WRITE = "instance_write"
    ACCESSOR = "accessor"
    PROMOTED_PARAMETER = "promoted_parameter"
    RECORD_COMPONENT = "record_component"
    ATTRIBUTE_DECLARATION = "attribute_declaration"
    ENUM_MEMBER = "enum_member"
