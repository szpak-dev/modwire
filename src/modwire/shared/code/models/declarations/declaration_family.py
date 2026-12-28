from enum import StrEnum


class DeclarationFamily(StrEnum):
    NAMESPACE = "namespace"
    CLASS = "class"
    ABSTRACT_CLASS = "abstract_class"
    INTERFACE = "interface"
    TYPE = "type"
    FUNCTION = "function"
    METHOD = "method"
    PROPERTY = "property"
    VALUE = "value"
    CALLABLE = "callable"
    SIGNATURE = "signature"
    CALLABLE_ALIAS = "callable_alias"

    def is_type(self) -> bool:
        return self in (
            DeclarationFamily.CLASS,
            DeclarationFamily.ABSTRACT_CLASS,
            DeclarationFamily.INTERFACE,
            DeclarationFamily.TYPE,
        )
