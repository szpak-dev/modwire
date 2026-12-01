from enum import StrEnum


class SourceTypeParameterBoundKind(StrEnum):
    NONE = "none"
    UPPER = "upper"
    CONSTRAINTS = "constraints"
