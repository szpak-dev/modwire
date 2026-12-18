from dataclasses import dataclass, replace

from wireup import injectable

from ....shared.code.models.callables.source_callable import SourceCallable
from ....shared.code.models.callables.source_parameter import SourceParameter
from ....shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ....shared.code.models.callables.source_signature import SourceSignature
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ....shared.code.models.declarations.source_declaration import SourceDeclaration
from ....shared.code.models.declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ....shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from ....shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ....shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from ....shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from ....shared.code.models.source_types.imported_member_form import SourceImportedMemberTypeForm
from ....shared.code.models.source_types.kind import SourceTypeKind
from ....shared.code.models.source_types.node import SourceTypeNode
from ....shared.code.models.source_types.observation import SourceTypeObservation
from ....shared.code.models.source_types.type_parameter import SourceTypeParameter
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.sources.source_file import SourceFile
from ....shared.code.models.sources.source_import import SourceImport
from ....shared.code.models.values.source_class_property import SourceClassProperty
from ....shared.code.models.values.source_property_payload_kind import SourcePropertyPayloadKind


@injectable
@dataclass(frozen=True)
class ImportedMemberResolver:
    def resolve(self, files: dict[FileId, SourceFile]) -> dict[FileId, SourceFile]:
        linked: dict[FileId, SourceFile] = {}
        for file_id, source in files.items():
            members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm] = {}
            for form in source.imported_members:
                imported = source.member_import(form)
                for owner in self.owners(files, imported, form.owner_name):
                    matches = [item for item in owner.properties if item.name == form.member_name]
                    if (
                        len(matches) == 1
                        and matches[0].payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER
                        and len(matches[0].origins) == 1
                    ):
                        members[form] = SourceEnumMemberTypeForm(
                            kind=SourceTypeKind.ENUM_MEMBER,
                            owner_declaration_id=owner.declaration_id,
                            member_declaration_id=matches[0].declaration_id,
                        )
            linked[file_id] = self.resolve_file(source, members) if members else source
        return linked

    def owners(
        self, files: dict[FileId, SourceFile], imported: SourceImport, name: str
    ) -> tuple[SourceDeclaration, ...]:
        visited: set[tuple[FileId, str]] = set()
        while imported.resolution is SourceDependencyResolution.RESOLVED and imported.target_file_id is not None:
            target = imported.target_file_id
            if (target, name) in visited:
                return ()
            visited.add((target, name))
            source = files[target]
            exports = [item for item in source.exports if item.name == name]
            if len(exports) != 1:
                return ()
            export = exports[0]
            if not export.is_reexport:
                binding = export.binding
                if binding.kind is not SourceBindingKind.RESOLVED or len(binding.declaration_ids) != 1:
                    return ()
                return tuple(
                    declaration
                    for declaration in source.declarations
                    if declaration.declaration_id == binding.declaration_ids[0]
                    and declaration.kind is SourceSymbolKind.ENUM
                )
            forwarded = [
                item
                for item in source.imports
                if any((symbol.alias if symbol.is_aliased else symbol.name) == name for symbol in item.imported_symbols)
            ]
            if (
                len(forwarded) != 1
                or forwarded[0].statement_id != export.statement_id
                or forwarded[0].normalized_path != export.normalized_path
                or forwarded[0].imported_name != export.local_name
            ):
                return ()
            imported = forwarded[0]
            name = export.local_name
        return ()

    def resolve_type(
        self, observation: SourceTypeObservation, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceTypeObservation:
        if not observation.limitations:
            return observation
        root = observation.root
        resolved: set[tuple[int, ...]] = set()
        for path, form in observation.imported_members().items():
            if form in members:
                root = self.replace_leaf(root, path, members[form])
                resolved.add(path)
        if not resolved:
            return observation
        return SourceTypeObservation(
            root=root, limitations=tuple(item for item in observation.limitations if item.node_path not in resolved)
        )

    def replace_leaf(
        self, node: SourceTypeNode, path: tuple[int, ...], form: SourceEnumMemberTypeForm
    ) -> SourceTypeNode:
        if not path:
            return SourceTypeNode(form=form, children=())
        index = path[0]
        child = self.replace_leaf(node.children[index], path[1:], form)
        return node.model_copy(update={"children": (*node.children[:index], child, *node.children[index + 1 :])})

    def resolve_file(
        self, source: SourceFile, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceFile:
        return source.model_copy(
            update={
                "declarations": tuple(self.declaration(item, members) for item in source.declarations),
                "functions": tuple(self.signature(item, members) for item in source.functions),
                "callable_values": tuple(self.signature(item, members) for item in source.callable_values),
                "anonymous_callables": tuple(self.signature(item, members) for item in source.anonymous_callables),
                "unresolved_methods": tuple(self.signature(item, members) for item in source.unresolved_methods),
                "declaration_relations": tuple(self.relation(item, members) for item in source.declaration_relations),
            }
        )

    def relation(
        self, item: SourceDeclarationRelation, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceDeclarationRelation:
        target = self.resolve_type(item.target_type, members)
        return replace(item, target_type=target) if target is not item.target_type else item

    def declaration(
        self, item: SourceDeclaration, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceDeclaration:
        payload = item.payload
        if payload.kind is SourceDeclarationPayloadKind.ALIAS:
            target = self.resolve_type(payload.target, members)
            if target is not payload.target:
                payload = payload.model_copy(update={"target": target})
        methods = tuple(self.signature(method, members) for method in item.methods)
        abstract_methods = tuple(self.signature(method, members) for method in item.abstract_methods)
        signatures = tuple(self.signature(signature, members) for signature in item.signatures)
        properties = tuple(self.resolve_property(prop, members) for prop in item.properties)
        type_parameters = tuple(self.type_parameter(param, members) for param in item.type_parameters)
        if (
            payload is item.payload
            and methods == item.methods
            and abstract_methods == item.abstract_methods
            and signatures == item.signatures
            and properties == item.properties
            and type_parameters == item.type_parameters
        ):
            return item
        return item.model_copy(
            update={
                "payload": payload,
                "methods": methods,
                "abstract_methods": abstract_methods,
                "signatures": signatures,
                "properties": properties,
                "type_parameters": type_parameters,
            }
        )

    def resolve_property(
        self, item: SourceClassProperty, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceClassProperty:
        observed = self.resolve_type(item.type, members)
        payload = item.payload
        if payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER:
            backing = self.resolve_type(payload.backing_type, members)
            if backing is not payload.backing_type:
                payload = payload.model_copy(update={"backing_type": backing})
        if observed is item.type and payload is item.payload:
            return item
        return replace(item, type=observed, payload=payload)

    def signature[T: SourceCallable | SourceSignature](
        self, item: T, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> T:
        parameters: list[SourceParameter | SourceUnsupportedParameter] = []
        for parameter in item.parameters:
            if parameter.kind is not SourceParameterKind.UNSUPPORTED:
                observed = self.resolve_type(parameter.type, members)
                if observed is not parameter.type:
                    parameter = parameter.model_copy(update={"type": observed})
            parameters.append(parameter)
        return_type = self.resolve_type(item.return_type, members)
        type_parameters = tuple(self.type_parameter(param, members) for param in item.type_parameters)
        if (
            return_type is item.return_type
            and tuple(parameters) == item.parameters
            and type_parameters == item.type_parameters
        ):
            return item
        return item.model_copy(
            update={"parameters": tuple(parameters), "return_type": return_type, "type_parameters": type_parameters}
        )

    def type_parameter(
        self, item: SourceTypeParameter, members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm]
    ) -> SourceTypeParameter:
        bounds = tuple(self.resolve_type(bound, members) for bound in item.bounds)
        default = self.resolve_type(item.default, members)
        if default is item.default and all(a is b for a, b in zip(bounds, item.bounds, strict=True)):
            return item
        return item.model_copy(update={"bounds": bounds, "default": default})
