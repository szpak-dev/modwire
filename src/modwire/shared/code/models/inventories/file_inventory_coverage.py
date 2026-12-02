from typing import Annotated

from pydantic import Field

from ....values.models.value_model import ValueModel
from ....values.models.value_reference import ValueReference
from .inventory_coverage import InventoryCoverage


class FileInventoryCoverage(ValueModel):
    declarations: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the declarations inventory."
    )
    functions: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the functions inventory."
    )
    values: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the values inventory."
    )
    callable_values: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the callable values inventory."
    )
    anonymous_callables: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the anonymous callables inventory."
    )
    namespaces: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the namespaces inventory."
    )
    exports: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the exports inventory."
    )
    unresolved_methods: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the unresolved methods inventory."
    )
    callable_aliases: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the callable aliases inventory."
    )
    member_relations: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the member relations inventory."
    )
