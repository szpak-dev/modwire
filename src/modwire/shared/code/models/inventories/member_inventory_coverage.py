from typing import Annotated

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..immutable_code_value import ImmutableCodeValue
from .inventory_coverage import InventoryCoverage


class MemberInventoryCoverage(ImmutableCodeValue):
    methods: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the methods inventory."
    )
    abstract_methods: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the abstract methods inventory."
    )
    properties: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the properties inventory."
    )
    signatures: Annotated[InventoryCoverage, ValueReference()] = Field(
        description="Completeness and limitations of the signatures inventory."
    )
