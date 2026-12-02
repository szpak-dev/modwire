from pydantic import Field

from ....values.models.value_model import ValueModel


class SourceImportedSymbol(ValueModel):
    name: str = Field(description="Name observed in the source.")
    alias: str = Field(description="Local alias recorded for the imported symbol.")
    is_aliased: bool = Field(description="Whether the binding supplies an explicit alias.")
    is_default: bool = Field(description="Whether this binding represents the language default export.")
    is_namespace: bool = Field(description="Whether this binding imports the namespace as a whole.")
    is_star: bool = Field(description="Whether this binding uses a wildcard import.")
