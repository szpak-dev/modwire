from typing import ClassVar, Self

from pydantic import Field, model_validator

from ....values.models.value_model import ValueModel
from ..callables.source_call_resolution import SourceCallResolution
from ..callables.source_parameter_kind import SourceParameterKind
from ..capabilities.capability_status import CapabilityStatus
from ..capabilities.fact_capability import FactCapability
from ..declarations.source_binding_kind import SourceBindingKind
from ..declarations.source_symbol_kind import SourceSymbolKind
from ..dependencies.dependency_graph import DependencyGraph
from ..failures.code_validation_error import CodeValidationError
from ..failures.code_violation import CodeViolation
from ..source_types.kind import SourceTypeKind
from ..source_types.observation import SourceTypeObservation
from ..sources.source_extraction import SourceExtraction
from ..sources.source_file import SourceFile
from ..values.source_property_payload_kind import SourcePropertyPayloadKind
from .code_map_producer import CodeMapProducer


class CodeMap(ValueModel):
    schema_version: ClassVar[int] = 21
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
        for source in self.extraction.files.values():
            for form in source.imported_members:
                source.member_import(form)
        sources = [source for source in self.extraction.files.values() if source.enum_member_reference_candidates]
        if not sources:
            return
        members = {
            (declaration.declaration_id, member.declaration_id)
            for source in self.extraction.files.values()
            for declaration in source.declarations
            if declaration.kind is SourceSymbolKind.ENUM
            for member in declaration.properties
            if member.payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
            and member.owner_declaration_id == declaration.declaration_id
        }
        for source in sources:
            if source.enum_member_reference_candidates.issubset(members):
                continue
            if not source.enum_member_references().issubset(members):
                raise CodeValidationError(CodeViolation.UNKNOWN_ENUM_MEMBER_REFERENCE, self.language)

    def validate_capabilities(self) -> None:
        type_coverage = next(
            item.status for item in self.producer.capabilities if item.capability is FactCapability.TYPE_REFERENCES
        )
        parameter_coverage = next(
            item.status for item in self.producer.capabilities if item.capability is FactCapability.PARAMETERS
        )
        descriptor = self.producer.extractor
        type_targets = {
            declaration.declaration_id
            for source in self.extraction.files.values()
            for declaration in source.declarations
            if declaration.declaration_id.family.is_type()
        }
        unknown_parameter = False
        known_parameter = False
        unknown_type = False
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
            for relation in source.declaration_relations:
                root = relation.target_type.root.form
                if root.kind is SourceTypeKind.NAMED and root.target != relation.target:
                    raise CodeValidationError(CodeViolation.UNKNOWN_DECLARATION_TARGET, relation.target_reference)
            for node in source.type_nodes:
                form = node.form
                if form.kind is SourceTypeKind.ABSENT:
                    continue
                if form.kind is SourceTypeKind.UNSUPPORTED:
                    unknown_type = True
                    continue
                disabled = CapabilityStatus.UNSUPPORTED
                if descriptor.type_forms[form.kind] is disabled:
                    raise CodeValidationError(CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.kind.value)
                if form.kind is SourceTypeKind.NAMED:
                    if node.children and descriptor.named_type_arguments is disabled:
                        raise CodeValidationError(CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.name)
                    if form.target.kind is SourceBindingKind.RESOLVED:
                        if descriptor.named_type_resolution is disabled:
                            raise CodeValidationError(
                                CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.name
                            )
                        if form.target.declaration_id not in type_targets:
                            raise CodeValidationError(CodeViolation.UNKNOWN_DECLARATION_TARGET, form.name)
                elif form.kind is SourceTypeKind.IMPORTED_MEMBER:
                    unknown_type = True
                elif form.kind is SourceTypeKind.CALLABLE:
                    if descriptor.callable_parameter_modes[form.parameter_mode] is disabled:
                        raise CodeValidationError(
                            CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.parameter_mode.value
                        )
                elif form.kind is SourceTypeKind.TUPLE:
                    if descriptor.tuple_element_modes[form.element_mode] is disabled:
                        raise CodeValidationError(
                            CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.element_mode.value
                        )
                elif form.kind is SourceTypeKind.WILDCARD and descriptor.wildcard_bounds[form.bound_kind] is disabled:
                    raise CodeValidationError(
                        CodeViolation.OBSERVED_TYPE_WITH_UNSUPPORTED_CAPABILITY, form.bound_kind.value
                    )
                if parameter_coverage is not CapabilityStatus.PARTIAL and form.kind is SourceTypeKind.CALLABLE:
                    for metadata in form.parameter_metadata:
                        if metadata.kind is SourceParameterKind.UNSUPPORTED:
                            unknown_parameter = True
                        else:
                            known_parameter = True
        if type_coverage is CapabilityStatus.SUPPORTED and unknown_type:
            raise CodeValidationError(CodeViolation.UNSUPPORTED_TYPE_WITH_SUPPORTED_CAPABILITY, self.language)
        if parameter_coverage is CapabilityStatus.SUPPORTED and unknown_parameter:
            raise CodeValidationError(CodeViolation.UNSUPPORTED_PARAMETER_WITH_SUPPORTED_CAPABILITY, self.language)
        if parameter_coverage is CapabilityStatus.UNSUPPORTED and known_parameter:
            raise CodeValidationError(CodeViolation.OBSERVED_PARAMETER_WITH_UNSUPPORTED_CAPABILITY, self.language)

    def type_slots(self, source_file: SourceFile) -> tuple[SourceTypeObservation, ...]:
        return source_file.type_slots()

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
