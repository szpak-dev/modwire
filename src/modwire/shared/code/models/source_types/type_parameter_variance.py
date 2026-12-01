from enum import StrEnum


class SourceTypeParameterVariance(StrEnum):
    UNDECLARED = "undeclared"
    INVARIANT = "invariant"
    COVARIANT = "covariant"
    CONTRAVARIANT = "contravariant"
