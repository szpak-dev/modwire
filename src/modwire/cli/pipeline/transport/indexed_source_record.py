from typing import Annotated

from pydantic import AfterValidator, ConfigDict, Field

from ....extraction.extractors.models.parsed_source_file import ParsedSourceFile
from ....shared.code.models.callables.source_authored_parameter_default import SourceAuthoredParameterDefault
from ....shared.code.models.callables.source_no_parameter_default import SourceNoParameterDefault
from ....shared.code.models.callables.source_overload_group_identity import SourceOverloadGroupIdentity
from ....shared.code.models.callables.source_parameter import SourceParameter
from ....shared.code.models.callables.source_parameter_metadata import SourceParameterMetadata
from ....shared.code.models.callables.source_standalone_callable import SourceStandaloneCallable
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.callables.source_unsupported_parameter_metadata import SourceUnsupportedParameterMetadata
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_alias_declaration_payload import SourceAliasDeclarationPayload
from ....shared.code.models.declarations.source_conventional_visibility import SourceConventionalVisibility
from ....shared.code.models.declarations.source_namespace_membership import SourceNamespaceMembership
from ....shared.code.models.declarations.source_no_namespace import SourceNoNamespace
from ....shared.code.models.declarations.source_no_visibility_convention import SourceNoVisibilityConvention
from ....shared.code.models.declarations.source_object_alias_declaration_payload import (
    SourceObjectAliasDeclarationPayload,
)
from ....shared.code.models.declarations.source_ordinary_declaration_payload import SourceOrdinaryDeclarationPayload
from ....shared.code.models.declarations.source_placement import SourcePlacement
from ....shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ....shared.code.models.declarations.source_signature_alias_declaration_payload import (
    SourceSignatureAliasDeclarationPayload,
)
from ....shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ....shared.code.models.inventories.inventory_coverage import InventoryCoverage
from ....shared.code.models.inventories.member_inventory_coverage import MemberInventoryCoverage
from ....shared.code.models.source_types.node import SourceTypeNode
from ....shared.code.models.source_types.observation import SourceTypeObservation
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.values.source_assigned_value import SourceAssignedValue
from ....shared.code.models.values.source_enum_member_property_payload import SourceEnumMemberPropertyPayload
from ....shared.code.models.values.source_ordinary_property_payload import SourceOrdinaryPropertyPayload
from ....shared.values.models.value_model import ValueModel
from ....shared.values.models.value_table import ValueTable


class IndexedSourceRecord(ValueModel):
    model_config = ConfigDict(cache_strings="all")
    source_id: FileId
    texts: Annotated[list[str], AfterValidator(ValueTable[str]().retain)]
    identities: Annotated[list[DeclarationIdentity], AfterValidator(ValueTable[DeclarationIdentity]().retain)]
    targets: Annotated[
        list[Annotated[SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceResolvedTarget | SourceUnresolvedTarget]().retain),
    ]
    coverages: Annotated[list[InventoryCoverage], AfterValidator(ValueTable[InventoryCoverage]().retain)]
    member_inventories: Annotated[
        list[MemberInventoryCoverage], AfterValidator(ValueTable[MemberInventoryCoverage]().retain)
    ]
    namespaces: Annotated[
        list[Annotated[SourceNoNamespace | SourceNamespaceMembership, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceNoNamespace | SourceNamespaceMembership]().retain),
    ]
    placements: Annotated[list[SourcePlacement], AfterValidator(ValueTable[SourcePlacement]().retain)]
    assignments: Annotated[list[SourceAssignedValue], AfterValidator(ValueTable[SourceAssignedValue]().retain)]
    visibility_conventions: Annotated[
        list[Annotated[SourceConventionalVisibility | SourceNoVisibilityConvention, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceConventionalVisibility | SourceNoVisibilityConvention]().retain),
    ]
    callable_memberships: Annotated[
        list[Annotated[SourceStandaloneCallable | SourceOverloadGroupIdentity, Field(discriminator="membership_kind")]],
        AfterValidator(ValueTable[SourceStandaloneCallable | SourceOverloadGroupIdentity]().retain),
    ]
    parameter_defaults: Annotated[
        list[Annotated[SourceNoParameterDefault | SourceAuthoredParameterDefault, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceNoParameterDefault | SourceAuthoredParameterDefault]().retain),
    ]
    parameter_metadata: Annotated[
        list[Annotated[SourceParameterMetadata | SourceUnsupportedParameterMetadata, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceParameterMetadata | SourceUnsupportedParameterMetadata]().retain),
    ]
    type_nodes: list[Annotated[SourceTypeNode, AfterValidator(ValueTable[SourceTypeNode]().retain_entry)]]
    types: Annotated[list[SourceTypeObservation], AfterValidator(ValueTable[SourceTypeObservation]().retain)]
    declaration_payloads: Annotated[
        list[
            Annotated[
                SourceOrdinaryDeclarationPayload
                | SourceAliasDeclarationPayload
                | SourceObjectAliasDeclarationPayload
                | SourceSignatureAliasDeclarationPayload,
                Field(discriminator="kind"),
            ]
        ],
        AfterValidator(
            ValueTable[
                SourceOrdinaryDeclarationPayload
                | SourceAliasDeclarationPayload
                | SourceObjectAliasDeclarationPayload
                | SourceSignatureAliasDeclarationPayload
            ]().retain
        ),
    ]
    property_payloads: Annotated[
        list[Annotated[SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload]().retain),
    ]
    parameters: Annotated[
        list[Annotated[SourceParameter | SourceUnsupportedParameter, Field(discriminator="kind")]],
        AfterValidator(ValueTable[SourceParameter | SourceUnsupportedParameter]().retain),
    ]
    facts: ParsedSourceFile
