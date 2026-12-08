from typing import Annotated

from pydantic import Field

from modwire.application import (
    SourceEnumMemberPropertyPayload,
    SourceOrdinaryPropertyPayload,
    SourcePropertyOriginKind,
    SourceTypeObservation,
)

from ...fixture_model import FixtureModel
from ..values.names.identifier import Identifier
from ..values.names.qualified_name import QualifiedName


class PropertyTypeExpectation(FixtureModel):
    owner: QualifiedName
    name: Identifier
    is_optional: bool
    type: SourceTypeObservation
    payload: Annotated[SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload, Field(discriminator="kind")]
    origins: tuple[SourcePropertyOriginKind, ...] = Field(min_length=1)
