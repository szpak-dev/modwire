from enum import StrEnum


class SourceWildcardBoundKind(StrEnum):
    UNBOUNDED = "unbounded"
    UPPER = "upper"
    LOWER = "lower"
