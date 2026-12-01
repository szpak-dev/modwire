from enum import StrEnum


class SourceParameterKind(StrEnum):
    POSITIONAL_ONLY = "positional_only"
    POSITIONAL_OR_NAMED = "positional_or_named"
    NAMED_ONLY = "named_only"
    VARIADIC_POSITIONAL = "variadic_positional"
    VARIADIC_NAMED = "variadic_named"
    BLOCK = "block"
    FORWARDING = "forwarding"
    UNSUPPORTED = "unsupported"
