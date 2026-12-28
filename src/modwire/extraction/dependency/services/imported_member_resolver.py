from dataclasses import dataclass, replace

from wireup import injectable

from ....shared.code.models.callables.source_callable import SourceCallable
from ....shared.code.models.callables.source_parameter import SourceParameter
from ....shared.code.models.callables.source_parameter_kind import SourceParameterKind
from ....shared.code.models.callables.source_signature import SourceSignature
from ....shared.code.models.callables.source_unsupported_parameter import SourceUnsupportedParameter
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_binding_kind import SourceBindingKind
from ....shared.code.models.declarations.source_declaration import SourceDeclaration
from ....shared.code.models.declarations.source_declaration_payload_kind import SourceDeclarationPayloadKind
from ....shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from ....shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ....shared.code.models.declarations.source_symbol_kind import SourceSymbolKind
from ....shared.code.models.declarations.source_unresolved_reason import SourceUnresolvedReason
from ....shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ....shared.code.models.dependencies.source_dependency_resolution import SourceDependencyResolution
from ....shared.code.models.source_types.enum_member_form import SourceEnumMemberTypeForm
from ....shared.code.models.source_types.imported_member_form import SourceImportedMemberTypeForm
from ....shared.code.models.source_types.kind import SourceTypeKind
from ....shared.code.models.source_types.limitation_kind import SourceTypeLimitationKind
from ....shared.code.models.source_types.node import SourceTypeNode
from ....shared.code.models.source_types.observation import SourceTypeObservation
from ....shared.code.models.source_types.type_parameter import SourceTypeParameter
from ....shared.code.models.sources.file_id import FileId
from ....shared.code.models.sources.import_identity import ImportIdentity
from ....shared.code.models.sources.source_file import SourceFile
from ....shared.code.models.sources.source_import import SourceImport
from ....shared.code.models.values.source_class_property import SourceClassProperty
from ....shared.code.models.values.source_property_payload_kind import SourcePropertyPayloadKind


@injectable
@dataclass(frozen=True)
class ImportedMemberResolver:
    def resolve(
        self,
        files: dict[FileId, SourceFile],
        identities: dict[FileId, tuple[ImportIdentity, ...]],
        qualified: dict[FileId, dict[str, tuple[DeclarationIdentity, ...]]],
    ) -> dict[FileId, SourceFile]:
        linked: dict[FileId, SourceFile] = {}
        for file_id, source in files.items():
            targets = (
                qualified[file_id]
                if file_id in qualified
                else self.imported_targets(source, files, identities)
            )
            members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm] = {}
            for form in source.imported_members:
                imported = source.member_import(form)
                for owner in self.owners(files, identities, imported, form.owner_name):
                    if owner.kind is not SourceSymbolKind.ENUM:
                        continue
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
            changes: dict[int, SourceTypeNode] = {}
            if members or any(targets.values()):
                for node in source.type_nodes:
                    self.link_node(node, targets, members, changes)
            linked[file_id] = self.resolve_file(source, changes) if changes else source
        return linked

    def imported_targets(
        self,
        source: SourceFile,
        files: dict[FileId, SourceFile],
        identities: dict[FileId, tuple[ImportIdentity, ...]],
    ) -> dict[str, tuple[DeclarationIdentity, ...]]:
        if not any(item.imported_symbols for item in source.imports):
            return {}
        names = source.external_type_names()
        targets: dict[str, tuple[DeclarationIdentity, ...]] = {}
        for imported in source.imports:
            for symbol in imported.imported_symbols:
                local = symbol.alias if symbol.is_aliased else symbol.name
                if local not in names or symbol.is_star or symbol.is_namespace:
                    continue
                if local in targets:
                    targets[local] = ()
                    continue
                targets[local] = tuple(
                    owner.declaration_id for owner in self.owners(files, identities, imported, symbol.name)
                )
        return targets

    def owners(
        self,
        files: dict[FileId, SourceFile],
        identities: dict[FileId, tuple[ImportIdentity, ...]],
        imported: SourceImport,
        name: str,
    ) -> tuple[SourceDeclaration, ...]:
        visited: set[tuple[FileId, str]] = set()
        while imported.resolution is SourceDependencyResolution.RESOLVED and imported.target_file_id is not None:
            target = imported.target_file_id
            if (target, name) in visited or imported.normalized_path not in identities[target]:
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
                    if declaration.declaration_id == binding.declaration_ids[0] and declaration.declaration_id.family.is_type()
                )
            forwarded = [
                item
                for item in source.imports
                if item.statement_id == export.statement_id
                and item.normalized_path == export.normalized_path
                and any(
                    symbol.name == export.local_name and (symbol.alias if symbol.is_aliased else symbol.name) == name
                    for symbol in item.imported_symbols
                )
            ]
            if len(forwarded) != 1:
                return ()
            imported = forwarded[0]
            name = export.local_name
        return ()

    def link_node(
        self,
        node: SourceTypeNode,
        targets: dict[str, tuple[DeclarationIdentity, ...]],
        members: dict[SourceImportedMemberTypeForm, SourceEnumMemberTypeForm],
        changes: dict[int, SourceTypeNode],
    ) -> None:
        form = node.form
        if form.kind is SourceTypeKind.IMPORTED_MEMBER and form in members:
            form = members[form]
        elif (
            form.kind is SourceTypeKind.NAMED
            and form.target.kind is SourceBindingKind.UNRESOLVED
            and form.target.reason is SourceUnresolvedReason.EXTERNAL
            and form.name in targets
        ):
            candidates = targets[form.name]
            if len(candidates) == 1:
                form = form.model_copy(update={"target": SourceResolvedTarget(declaration_id=candidates[0])})
            elif candidates:
                form = form.model_copy(update={"target": SourceUnresolvedTarget(reason=SourceUnresolvedReason.AMBIGUOUS)})
        children = node.children
        if children and any(id(child) in changes for child in children):
            children = tuple(changes[id(child)] if id(child) in changes else child for child in children)
        if form is not node.form or children is not node.children:
            changes[id(node)] = node.model_copy(update={"form": form, "children": children})

    def resolve_type(
        self, observation: SourceTypeObservation, changes: dict[int, SourceTypeNode]
    ) -> SourceTypeObservation:
        key = id(observation.root)
        if key not in changes:
            return observation
        if not observation.limitations:
            return observation.model_copy(update={"root": changes[key]})
        return SourceTypeObservation(
            root=changes[key],
            limitations=tuple(
                item
                for item in observation.limitations
                if item.reason is not SourceTypeLimitationKind.UNRESOLVED_MEMBER
                or id(observation.node_at(item.node_path)) not in changes
            ),
        )

    def resolve_file(
        self, source: SourceFile, changes: dict[int, SourceTypeNode]
    ) -> SourceFile:
        return source.model_copy(
            update={
                "declarations": tuple(self.declaration(item, changes) for item in source.declarations),
                "functions": tuple(self.signature(item, changes) for item in source.functions),
                "callable_values": tuple(self.signature(item, changes) for item in source.callable_values),
                "anonymous_callables": tuple(self.signature(item, changes) for item in source.anonymous_callables),
                "unresolved_methods": tuple(self.signature(item, changes) for item in source.unresolved_methods),
                "declaration_relations": tuple(self.relation(item, changes) for item in source.declaration_relations),
            }
        )

    def relation(
        self, item: SourceDeclarationRelation, changes: dict[int, SourceTypeNode]
    ) -> SourceDeclarationRelation:
        target = self.resolve_type(item.target_type, changes)
        if target is item.target_type:
            return item
        form = target.root.form
        binding = form.target if form.kind is SourceTypeKind.NAMED else item.target
        return replace(item, target_type=target, target=binding)

    def declaration(
        self, item: SourceDeclaration, changes: dict[int, SourceTypeNode]
    ) -> SourceDeclaration:
        payload = item.payload
        if payload.kind is SourceDeclarationPayloadKind.ALIAS:
            target = self.resolve_type(payload.target, changes)
            if target is not payload.target:
                payload = payload.model_copy(update={"target": target})
        methods = tuple(self.signature(method, changes) for method in item.methods)
        abstract_methods = tuple(self.signature(method, changes) for method in item.abstract_methods)
        signatures = tuple(self.signature(signature, changes) for signature in item.signatures)
        properties = tuple(self.resolve_property(prop, changes) for prop in item.properties)
        type_parameters = tuple(self.type_parameter(param, changes) for param in item.type_parameters)
        if (
            payload is item.payload
            and all(a is b for a, b in zip(methods, item.methods, strict=True))
            and all(a is b for a, b in zip(abstract_methods, item.abstract_methods, strict=True))
            and all(a is b for a, b in zip(signatures, item.signatures, strict=True))
            and all(a is b for a, b in zip(properties, item.properties, strict=True))
            and all(a is b for a, b in zip(type_parameters, item.type_parameters, strict=True))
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
        self, item: SourceClassProperty, changes: dict[int, SourceTypeNode]
    ) -> SourceClassProperty:
        observed = self.resolve_type(item.type, changes)
        payload = item.payload
        if payload.kind is SourcePropertyPayloadKind.ENUM_MEMBER:
            backing = self.resolve_type(payload.backing_type, changes)
            if backing is not payload.backing_type:
                payload = payload.model_copy(update={"backing_type": backing})
        if observed is item.type and payload is item.payload:
            return item
        return replace(item, type=observed, payload=payload)

    def signature[T: SourceCallable | SourceSignature](
        self, item: T, changes: dict[int, SourceTypeNode]
    ) -> T:
        parameters: list[SourceParameter | SourceUnsupportedParameter] = []
        for parameter in item.parameters:
            if parameter.kind is not SourceParameterKind.UNSUPPORTED:
                observed = self.resolve_type(parameter.type, changes)
                if observed is not parameter.type:
                    parameter = parameter.model_copy(update={"type": observed})
            parameters.append(parameter)
        return_type = self.resolve_type(item.return_type, changes)
        type_parameters = tuple(self.type_parameter(param, changes) for param in item.type_parameters)
        if (
            return_type is item.return_type
            and all(a is b for a, b in zip(parameters, item.parameters, strict=True))
            and all(a is b for a, b in zip(type_parameters, item.type_parameters, strict=True))
        ):
            return item
        return item.model_copy(
            update={"parameters": tuple(parameters), "return_type": return_type, "type_parameters": type_parameters}
        )

    def type_parameter(
        self, item: SourceTypeParameter, changes: dict[int, SourceTypeNode]
    ) -> SourceTypeParameter:
        bounds = tuple(self.resolve_type(bound, changes) for bound in item.bounds)
        default = self.resolve_type(item.default, changes)
        if default is item.default and all(a is b for a, b in zip(bounds, item.bounds, strict=True)):
            return item
        return item.model_copy(update={"bounds": bounds, "default": default})
