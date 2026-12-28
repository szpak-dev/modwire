from pydantic import TypeAdapter

from modwire.application import (
    DeclarationIdentity,
    FileInventoryCoverage,
    MemberInventoryCoverage,
    SourceDeclarationRelation,
    SourceExport,
    SourceParameter,
    SourcePlacement,
    SourceSignature,
    SourceTypeObservation,
    SourceUnresolvedMethod,
)

from .claim_result import ClaimResult
from .language_capability_matrix.oracle.observation import PublicFactObservation
from .language_capability_matrix.oracle.property_type import PropertyTypeExpectation


class ObservationSerializers:
    def __init__(self) -> None:
        self.claim_results = TypeAdapter(tuple[ClaimResult, ...])
        self.observations = TypeAdapter(PublicFactObservation)
        self.owners = TypeAdapter(tuple[tuple[DeclarationIdentity, DeclarationIdentity], ...])
        self.signatures = TypeAdapter(tuple[SourceSignature, ...])
        self.parameters = TypeAdapter(tuple[tuple[SourceParameter, ...], ...])
        self.types = TypeAdapter(tuple[SourceTypeObservation, ...])
        self.properties = TypeAdapter(tuple[PropertyTypeExpectation, ...])
        self.unresolved_methods = TypeAdapter(tuple[SourceUnresolvedMethod, ...])
        self.placements = TypeAdapter(tuple[tuple[DeclarationIdentity, SourcePlacement], ...])
        self.exports = TypeAdapter(tuple[SourceExport, ...])
        self.relations = TypeAdapter(tuple[SourceDeclarationRelation, ...])
        self.file_inventories = TypeAdapter(FileInventoryCoverage)
        self.member_inventories = TypeAdapter(tuple[tuple[DeclarationIdentity, MemberInventoryCoverage], ...])
