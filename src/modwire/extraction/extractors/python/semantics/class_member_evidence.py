from dataclasses import dataclass

from .....shared.code.models.source_types.observation import SourceTypeObservation
from .....shared.code.models.values.source_enum_member_property_payload import SourceEnumMemberPropertyPayload
from .....shared.code.models.values.source_member_kind import SourceMemberKind
from .....shared.code.models.values.source_ordinary_property_payload import SourceOrdinaryPropertyPayload
from .....shared.code.models.values.source_property_origin_kind import SourcePropertyOriginKind


@dataclass(frozen=True)
class PythonClassMemberEvidence:
    type: SourceTypeObservation
    is_optional: bool
    origin_kind: SourcePropertyOriginKind
    member_kind: SourceMemberKind
    payload: SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload
