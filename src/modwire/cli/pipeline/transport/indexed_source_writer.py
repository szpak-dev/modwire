from collections.abc import Callable, Hashable
from copy import deepcopy
from functools import cached_property, singledispatchmethod

from pydantic import TypeAdapter
from pydantic_core import SchemaSerializer
from pydantic_core.core_schema import SerializerFunctionWrapHandler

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
from ..models.extractor_contract_error import ExtractorContractError
from ..models.extractor_contract_violation import ExtractorContractViolation
from .indexed_source_record import IndexedSourceRecord


class IndexedSourceWriter:
    def __init__(self, language: str) -> None:
        self.language = language
        self.tables: dict[str, list[Hashable]] = {
            "texts": [],
            "identities": [],
            "targets": [],
            "coverages": [],
            "member_inventories": [],
            "namespaces": [],
            "placements": [],
            "assignments": [],
            "visibility_conventions": [],
            "callable_memberships": [],
            "parameter_defaults": [],
            "parameter_metadata": [],
            "type_nodes": [],
            "types": [],
            "declaration_payloads": [],
            "property_payloads": [],
            "parameters": [],
        }
        self.indices: dict[int, int] = {}
        self.references: dict[Hashable, tuple[str, int]] = {}
        self.identities: dict[int, tuple[str, int]] = {}
        self.schemas: set[int] = set()
        self.reference_schemas: list[dict[str, object]] = []
        self.scalar_fields: list[dict[str, object]] = []

    @cached_property
    def table_name_dispatch(self) -> Callable[[Hashable], str]:
        return self.table_name

    @cached_property
    def serializers(self) -> tuple[SchemaSerializer, SchemaSerializer]:
        adapter = TypeAdapter(IndexedSourceRecord)
        adapter.rebuild()
        schema = deepcopy(adapter.core_schema)
        self.rewrite(schema)
        discovery = SchemaSerializer(schema, _use_prebuilt=False)
        self.schemas.clear()
        for field in self.scalar_fields:
            del field["serialization_exclude"]
        self.scalar_fields.clear()
        for reference in self.reference_schemas:
            reference["serialization"] = {
                "type": "function-plain",
                "function": self.reference,
                "return_schema": {"type": "int"},
            }
        serializer = SchemaSerializer(schema, _use_prebuilt=False)
        self.schemas.clear()
        self.reference_schemas.clear()
        return discovery, serializer

    @singledispatchmethod
    def rewrite(self, schema: object) -> None:
        return

    @rewrite.register(dict)
    def rewrite_mapping(self, schema: dict[str, object]) -> None:
        identity = id(schema)
        if identity in self.schemas:
            return
        self.schemas.add(identity)
        for value in schema.values():
            self.rewrite(value)
        if (
            "type" in schema
            and schema["type"] == "model-field"
            and "serialization_exclude" not in schema
            and self.scalar_schema(schema["schema"])
        ):
            schema["serialization_exclude"] = True
            self.scalar_fields.append(schema)
        if (
            "metadata" in schema
            and self.reference_metadata(schema["metadata"])
            and self.indexed_schema(schema["serialization"])
        ):
            self.reference_schemas.append(schema)
            schema["serialization"] = {
                "type": "function-wrap",
                "function": self.discover_reference,
                "schema": schema["serialization"],
            }

    @rewrite.register(list)
    def rewrite_sequence(self, schemas: list[object]) -> None:
        for schema in schemas:
            self.rewrite(schema)

    @singledispatchmethod
    def reference_metadata(self, metadata: object) -> bool:
        return False

    @reference_metadata.register(dict)
    def mapping_reference_metadata(self, metadata: dict[str, object]) -> bool:
        return "modwire_reference" in metadata

    @singledispatchmethod
    def indexed_schema(self, schema: object) -> bool:
        raise ExtractorContractError(
            self.language,
            ExtractorContractViolation.INVALID_OUTPUT,
            (),
            (),
            (),
            "Reference serialization schema must be a mapping.",
        )

    @indexed_schema.register(dict)
    def indexed_mapping(self, schema: dict[str, object]) -> bool:
        return schema["type"] != "str"

    @singledispatchmethod
    def scalar_schema(self, schema: object) -> bool:
        return False

    @scalar_schema.register(dict)
    def scalar_mapping(self, schema: dict[str, object]) -> bool:
        kind = schema["type"]
        if kind in ("str", "int", "float", "bool", "literal", "none"):
            return True
        if kind in ("default", "nullable"):
            return self.scalar_schema(schema["schema"])
        return "serialization" in schema and self.scalar_schema(schema["serialization"])

    def discover_reference(self, value: Hashable, handler: SerializerFunctionWrapHandler) -> int:
        identity = id(value)
        reference = self.identities.get(identity)
        if reference is not None:
            return reference[1]
        reference = self.references.get(value)
        if reference is None:
            handler(value)
            table = self.table_name_dispatch(value)
            reference = (table, len(self.tables[table]))
            self.references[value] = reference
            self.tables[table].append(value)
        self.identities[identity] = reference
        return reference[1]

    def reference(self, value: Hashable) -> int:
        return self.indices[id(value)]

    def write(self, source_id: FileId, facts: ParsedSourceFile) -> bytes:
        for table in self.tables.values():
            table.clear()
        self.references.clear()
        self.identities.clear()
        self.indices.clear()
        record = IndexedSourceRecord.model_construct(_fields_set=None, source_id=source_id, facts=facts, **self.tables)
        discovery, serializer = self.serializers
        discovery.to_json(record)
        offset = 0
        offsets: dict[str, int] = {}
        for name, values in self.tables.items():
            offsets[name] = offset
            offset += len(values)
        self.indices = {identity: offsets[table] + index for identity, (table, index) in self.identities.items()}
        return serializer.to_json(record)

    @singledispatchmethod
    def table_name(self, value: Hashable) -> str:
        raise ExtractorContractError(
            self.language,
            ExtractorContractViolation.INVALID_OUTPUT,
            (),
            (),
            (),
            f"Unsupported indexed value: {type(value).__name__}",
        )

    @table_name.register(str)
    def texts_table(self, value: str) -> str:
        return "texts"

    @table_name.register(DeclarationIdentity)
    def identities_table(self, value: DeclarationIdentity) -> str:
        return "identities"

    @table_name.register(SourceResolvedTarget)
    @table_name.register(SourceUnresolvedTarget)
    def targets_table(self, value: SourceResolvedTarget | SourceUnresolvedTarget) -> str:
        return "targets"

    @table_name.register(InventoryCoverage)
    def coverages_table(self, value: InventoryCoverage) -> str:
        return "coverages"

    @table_name.register(MemberInventoryCoverage)
    def member_inventories_table(self, value: MemberInventoryCoverage) -> str:
        return "member_inventories"

    @table_name.register(SourceNoNamespace)
    @table_name.register(SourceNamespaceMembership)
    def namespaces_table(self, value: SourceNoNamespace | SourceNamespaceMembership) -> str:
        return "namespaces"

    @table_name.register(SourcePlacement)
    def placements_table(self, value: SourcePlacement) -> str:
        return "placements"

    @table_name.register(SourceAssignedValue)
    def assignments_table(self, value: SourceAssignedValue) -> str:
        return "assignments"

    @table_name.register(SourceConventionalVisibility)
    @table_name.register(SourceNoVisibilityConvention)
    def visibility_conventions_table(self, value: SourceConventionalVisibility | SourceNoVisibilityConvention) -> str:
        return "visibility_conventions"

    @table_name.register(SourceStandaloneCallable)
    @table_name.register(SourceOverloadGroupIdentity)
    def callable_memberships_table(self, value: SourceStandaloneCallable | SourceOverloadGroupIdentity) -> str:
        return "callable_memberships"

    @table_name.register(SourceNoParameterDefault)
    @table_name.register(SourceAuthoredParameterDefault)
    def parameter_defaults_table(self, value: SourceNoParameterDefault | SourceAuthoredParameterDefault) -> str:
        return "parameter_defaults"

    @table_name.register(SourceParameterMetadata)
    @table_name.register(SourceUnsupportedParameterMetadata)
    def parameter_metadata_table(self, value: SourceParameterMetadata | SourceUnsupportedParameterMetadata) -> str:
        return "parameter_metadata"

    @table_name.register(SourceTypeNode)
    def type_nodes_table(self, value: SourceTypeNode) -> str:
        return "type_nodes"

    @table_name.register(SourceTypeObservation)
    def types_table(self, value: SourceTypeObservation) -> str:
        return "types"

    @table_name.register(SourceOrdinaryDeclarationPayload)
    @table_name.register(SourceAliasDeclarationPayload)
    @table_name.register(SourceObjectAliasDeclarationPayload)
    @table_name.register(SourceSignatureAliasDeclarationPayload)
    def declaration_payloads_table(
        self,
        value: SourceOrdinaryDeclarationPayload
        | SourceAliasDeclarationPayload
        | SourceObjectAliasDeclarationPayload
        | SourceSignatureAliasDeclarationPayload,
    ) -> str:
        return "declaration_payloads"

    @table_name.register(SourceOrdinaryPropertyPayload)
    @table_name.register(SourceEnumMemberPropertyPayload)
    def property_payloads_table(self, value: SourceOrdinaryPropertyPayload | SourceEnumMemberPropertyPayload) -> str:
        return "property_payloads"

    @table_name.register(SourceParameter)
    @table_name.register(SourceUnsupportedParameter)
    def parameters_table(self, value: SourceParameter | SourceUnsupportedParameter) -> str:
        return "parameters"
