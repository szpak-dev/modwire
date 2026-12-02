from typing import Annotated

from pydantic import Field

from ....values.models.value_reference import ValueReference
from ..source_types.observation import SourceTypeObservation
from .source_parameter_metadata import SourceParameterMetadata


class SourceParameter(SourceParameterMetadata):
    type: Annotated[SourceTypeObservation, ValueReference()] = Field(
        description="Observed type with explicit absence and unsupported states."
    )
