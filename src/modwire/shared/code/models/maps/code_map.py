from typing import ClassVar, Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..callables.source_call_resolution import SourceCallResolution
from ..callables.source_parameter_kind import SourceParameterKind
from ..capabilities.capability_status import CapabilityStatus
from ..capabilities.fact_capability import FactCapability
from ..declarations.declaration_identity import DeclarationIdentity
from ..declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ..declarations.source_symbol_kind import SourceSymbolKind
from ..dependencies.dependency_graph import DependencyGraph
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.kind import SourceTypeKind
from ..source_types.node import SourceTypeNode
from ..source_types.observation import SourceTypeObservation
from ..source_types.type_parameter import SourceTypeParameter
from ..sources.source_extraction import SourceExtraction
from ..sources.source_file import SourceFile
from ..values.source_property_payload_kind import SourcePropertyPayloadKind
from .code_map_producer import CodeMapProducer


class CodeMap(ValueModel):
    schema_version: ClassVar[int] = 19
    """Version of the published document schema."""
    language: str = Field(description="Source language identifier.")
    producer: CodeMapProducer = Field(
        description="Modwire and extractor provenance with declared observation capabilities."
    )
    extraction: SourceExtraction = Field(description="Extracted source facts, inventory, and scan metrics.")
    dependency_graph: DependencyGraph = Field(description="Tracked source dependencies and their resolution evidence.")

    @model_validator(mode="after")
    def validate_document(self) -> Self:
        return self.validate_facts()

    def validate_facts(self) -> Self:
        self.validate_producer_language()
        self.validate_resolved_call_targets()
        self.validate_capabilities()
        self.validate_enum_member_references()
        return self

    def validate_producer_language(self) -> None:
        if self.language != self.producer.extractor.language:
            raise CodeValidationError(CodeViolation.INCONSISTENT_PRODUCER_LANGUAGE, self.language)

    def validate_resolved_call_targets(self) -> None:
        targets = {
            call.target_callable_id
            for source_file in self.extraction.files.values()
            for call in source_file.calls
            if call.resolution is SourceCallResolution.RESOLVED
        }
        if targets:
            callable_ids = {
                item.declaration_id
                for source_file in self.extraction.files.values()
                for item in source_file.canonical_callables()
            }
            if not targets.issubset(callable_ids):
                raise CodeValidationError(CodeViolation.UNKNOWN_RESOLVED_CALL_TARGET, self.language)

    def validate_enum_member_references(self) -> None:
        references: set[tuple[DeclarationIdentity, DeclarationIdentity]] = set()
        seen: set[int] = set()
        for source in self.extraction.files.values():
            pending = [slot.root for slot in self.type_slots(source)]
            while pending:
                node = pending.pop()
                if id(node) in seen:
                    continue
                seen.add(id(node))
                if node.form.kind is SourceTypeKind.ENUM_MEMBER:
                    references.add((node.form.owner_declaration_id, node.form.member_declaration_id))
                pending.extend(node.children)
        if references:
            members = {
                (declaration.declaration_id, member.declaration_id)
                for source in self.extraction.files.values()
                for declaration in source.declarations
                if declaration.kind is SourceSymbolKind.ENUM
                for member in declaration.properties
                if member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
                and member.owner_declaration_id == declaration.declaration_id
            }
            if not references.issubset(members):
                raise CodeValidationError(CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE, self.language)

    def validate_capabilities(self) -> None:
        type_coverage = next(
            item.status for item in self.producer.capabilities if item.capability is FactCapability.TYPE_REFERENCES
        )
        parameter_coverage = next(
            item.status for item in self.producer.capabilities if item.capability is FactCapability.PARAMETERS
        )
        if type_coverage is CapabilityStatus.PARTIAL and parameter_coverage is CapabilityStatus.PARTIAL:
            return
        unknown_parameter = False
        known_parameter = False
        unknown_type = False
        known_type = False
        seen: set[int] = set()
        for source in self.extraction.files.values():
            if parameter_coverage is not CapabilityStatus.PARTIAL:
                for callable_ in source.canonical_callables():
                    for parameter in callable_.parameters:
                        if parameter.kind is SourceParameterKind.UNSUPPORTED:
                            unknown_parameter = True
                        else:
                            known_parameter = True
                for declaration in source.declarations:
                    for signature in declaration.signatures:
                        for parameter in signature.parameters:
                            if parameter.kind is SourceParameterKind.UNSUPPORTED:
                                unknown_parameter = True
                            else:
                                known_parameter = True
            pending: list[SourceTypeNode] = [slot.root for slot in self.type_slots(source)]
            while pending:
                node = pending.pop()
                key = id(node)
                if key in seen:
                    continue
                seen.add(key)
                form = node.form
                if type_coverage is not CapabilityStatus.PARTIAL:
                    if form.kind is SourceTypeKind.UNSUPPORTED:
                        unknown_type = True
                    else:
                        known_type = True
                if parameter_coverage is not CapabilityStatus.PARTIAL and form.kind is SourceTypeKind.CALLABLE:
                    for metadata in form.parameter_metadata:
                        if metadata.kind is SourceParameterKind.UNSUPPORTED:
                            unknown_parameter = True
                        else:
                            known_parameter = True
                pending.extend(node.children)
        if type_coverage is CapabilityStatus.SUPPORTED and unknown_type:
            raise CodeValidationError(CodeViolation.UNSUPPORTED_TYPE_WITH_SUPPORTED_CAPABILITY, self.language)
        if type_coverage is CapabilityStatus.UNSUPPORTED and known_type:
            raise CodeValidationError(CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, self.language)
        if parameter_coverage is CapabilityStatus.SUPPORTED and unknown_parameter:
            raise CodeValidationError(CodeViolation.UNSUPPORTED_PARAMETER_WITH_SUPPORTED_CAPABILITY, self.language)
        if parameter_coverage is CapabilityStatus.UNSUPPORTED and known_parameter:
            raise CodeValidationError(CodeViolation.OBSERVED_PARAMETER_WITH_UNSUPPORTED_CAPABILITY, self.language)

    def type_slots(self, source_file: SourceFile) -> tuple[SourceTypeObservation, ...]:
        slots: list[SourceTypeObservation] = []
        parameters: list[SourceTypeParameter] = []
        for callable_ in source_file.canonical_callables():
            slots.append(callable_.return_type)
            slots.extend(item.type for item in callable_.parameters if item.kind is not SourceParameterKind.UNSUPPORTED)
            parameters.extend(callable_.type_parameters)
        for declaration in source_file.declarations:
            slots.extend(property_.type for property_ in declaration.properties)
            slots.extend(
                property_.payload.backing_type
                for property_ in declaration.properties
                if property_.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            )
            parameters.extend(declaration.type_parameters)
            if declaration.payload.kind is SourceDeclarationPayloadKind.ALIAS:
                slots.append(declaration.payload.target)
            for signature in declaration.signatures:
                slots.append(signature.return_type)
                slots.extend(
                    item.type for item in signature.parameters if item.kind is not SourceParameterKind.UNSUPPORTED
                )
                parameters.extend(signature.type_parameters)
        for parameter in parameters:
            slots.extend(parameter.bounds)
            slots.append(parameter.default)
        slots.extend(relation.target_type for relation in source_file.declaration_relations)
        return tuple(slots)

    def type_kinds(self, slot: SourceTypeObservation) -> tuple[SourceTypeKind, ...]:
        kinds: list[SourceTypeKind] = []
        pending = [slot.root]
        while pending:
            node = pending.pop()
            kinds.append(node.form.kind)
            pending.extend(reversed(node.children))
        return tuple(kinds)

    def type_reference_names(self, slot: SourceTypeObservation) -> tuple[str, ...]:
        names: list[str] = []
        pending = [slot.root]
        while pending:
            node = pending.pop()
            form = node.form
            if form.kind is SourceTypeKind.NAMED:
                names.append(form.name)
            pending.extend(reversed(node.children))
        return tuple(names)

    def nested_type_reference_names(self, slot: SourceTypeObservation) -> tuple[str, ...]:
        names: list[str] = []
        pending = list(reversed(slot.root.children))
        while pending:
            node = pending.pop()
            form = node.form
            if form.kind is SourceTypeKind.NAMED:
                names.append(form.name)
            pending.extend(reversed(node.children))
        return tuple(names)

    def type_tokens(self, slot: SourceTypeObservation) -> tuple[str, ...]:
        tokens: list[str] = []
        pending = [slot.root]
        while pending:
            node = pending.pop()
            form = node.form
            tokens.append(f"named:{form.name}" if form.kind is SourceTypeKind.NAMED else form.kind.value)
            pending.extend(reversed(node.children))
        return tuple(tokens)
