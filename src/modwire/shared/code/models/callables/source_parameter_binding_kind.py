from enum import StrEnum


class SourceParameterBindingKind(StrEnum):
    NAMED = "named"
    PATTERN = "pattern"
    ANONYMOUS = "anonymous"
