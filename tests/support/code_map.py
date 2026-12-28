import hashlib
import json
from collections.abc import Mapping
from pathlib import PurePosixPath

from modwire.application import (
    CodeMap,
    FactCapability,
    QueryableCodeMap,
    RelationshipFamily,
    SourceCallableTypeParameterMode,
    SourceTupleElementMode,
    SourceTypeKind,
    SourceWildcardBoundKind,
)


class CodeMapFactory:
    def queryable(
        self,
        files: Mapping[str, Mapping[str, object]],
        edges: tuple[tuple[str, str | None, str, str], ...],
    ) -> QueryableCodeMap:
        source_files = {source_id: self.source_file(source_id, values) for source_id, values in files.items()}
        import_identities = {
            str(source_file["import_identity"]): source_id for source_id, source_file in source_files.items()
        }
        nodes = {source_id: {"id": source_id, "kind": "file"} for source_id in source_files}
        dependency_edges = []
        for source_id, target_id, resolution, specifier in edges:
            if target_id is not None:
                nodes.setdefault(target_id, {"id": target_id, "kind": "file"})
            dependency_edges.append(
                {
                    "from_id": source_id,
                    "to_id": target_id,
                    "specifier": specifier,
                    "resolution": resolution,
                    "kind": "imports",
                }
            )
        source_artifacts = [
            {
                "source_id": source_id,
                "relative_path": source_id,
                "content_digest": hashlib.sha256(source_id.encode("utf-8")).hexdigest(),
            }
            for source_id in sorted(source_files)
        ]
        source_manifest_payload = {
            "policy": {"excluded_patterns": [], "follow_symlinks": False},
            "runtime": {"version": "example 1", "resource_digest": "0" * 64},
            "sources": source_artifacts,
        }
        source_manifest_digest = hashlib.sha256(
            json.dumps(
                source_manifest_payload,
                ensure_ascii=False,
                separators=(",", ":"),
                sort_keys=True,
            ).encode("utf-8")
        ).hexdigest()
        code_map = CodeMap.model_validate(
            {
                "language": "example",
                "producer": {
                    "modwire_version": "1.0.0",
                    "extractor": {
                        "id": "example.extractor",
                        "version": "1",
                        "language": "example",
                        "runtime": "example",
                        "type_forms": {
                            kind: "unsupported"
                            for kind in SourceTypeKind
                            if kind not in (SourceTypeKind.ABSENT, SourceTypeKind.UNSUPPORTED)
                        },
                        "named_type_arguments": "unsupported",
                        "named_type_resolution": "unsupported",
                        "callable_parameter_modes": dict.fromkeys(SourceCallableTypeParameterMode, "unsupported"),
                        "tuple_element_modes": dict.fromkeys(SourceTupleElementMode, "unsupported"),
                        "wildcard_bounds": dict.fromkeys(SourceWildcardBoundKind, "unsupported"),
                    },
                    "capabilities": [
                        {
                            "capability": capability.value,
                            "status": "partial" if capability is FactCapability.PARAMETERS else "unsupported",
                            "explanation": "Synthetic test maps do not claim extractor coverage.",
                        }
                        for capability in FactCapability
                    ],
                    "relationship_capabilities": [
                        {
                            "family": family.value,
                            "evidence_requirements": [capability.value for capability in family.evidence_requirements],
                            "semantics": "unsupported",
                            "semantics_explanation": "Synthetic test maps do not claim relationship semantics.",
                            "inventory": "unsupported",
                            "inventory_explanation": "Synthetic test maps do not claim relationship inventory.",
                        }
                        for family in RelationshipFamily
                    ],
                },
                "extraction": {
                    "files": source_files,
                    "import_identities": import_identities,
                    "manifest": {
                        **source_manifest_payload,
                        "digest_algorithm": "sha256",
                        "digest": source_manifest_digest,
                    },
                    "files_found": len(source_files),
                    "files_excluded": 0,
                    "directories_pruned": 0,
                },
                "dependency_graph": {"nodes": nodes, "edges": dependency_edges},
            }
        )
        return QueryableCodeMap(code_map=code_map)

    def source_file(self, source_id: str, values: Mapping[str, object]) -> dict[str, object]:
        defaults: dict[str, object] = {
            "file_id": source_id,
            "import_identity": str(PurePosixPath(source_id).with_suffix("")),
            "imports": [],
            "exports": [],
            "namespaces": [],
            "declarations": [],
            "functions": [],
            "values": [],
            "callable_values": [],
            "anonymous_callables": [],
            "calls": [],
            "declaration_relations": [],
            "unresolved_methods": [],
            "callable_aliases": [],
            "member_relations": [],
            "inventory": self.file_inventory(),
            "line_count": 1,
            "code_line_count": 1,
            "public_symbol_count": 0,
        }
        source_file = {**defaults, **values}
        declaration_families = {
            "class": "class",
            "record": "class",
            "enum": "class",
            "abstract_class": "abstract_class",
            "interface": "interface",
            "annotation": "interface",
            "trait": "type",
            "module": "type",
            "type_alias": "type",
        }
        source_file["functions"] = [
            {
                **declaration,
                "source_id": source_id,
                "qualified_name": declaration["name"],
                "placement": self.file_placement(),
                "declaration_id": {
                    "source_id": source_id,
                    "family": "function",
                    "qualified_name": declaration["name"],
                    "ordinal": ordinal,
                    "content_digest": hashlib.sha256(source_id.encode("utf-8")).hexdigest(),
                },
            }
            for ordinal, declaration in enumerate(source_file["functions"], start=1)
        ]
        source_file["values"] = [
            {
                **declaration,
                "placement": self.file_placement(),
                "declaration_id": {
                    "source_id": source_id,
                    "family": "value",
                    "qualified_name": declaration["name"],
                    "ordinal": ordinal,
                    "content_digest": hashlib.sha256(source_id.encode("utf-8")).hexdigest(),
                },
            }
            for ordinal, declaration in enumerate(source_file["values"], start=1)
        ]
        declarations: list[dict[str, object]] = []
        for ordinal, declaration in enumerate(source_file["declarations"], start=1):
            declaration_id = {
                "source_id": source_id,
                "family": declaration_families[str(declaration["kind"])],
                "qualified_name": declaration["name"],
                "ordinal": ordinal,
                "content_digest": hashlib.sha256(source_id.encode("utf-8")).hexdigest(),
            }
            methods = [
                {
                    **method,
                    "source_id": source_id,
                    "qualified_name": f"{declaration['name']}.{method['name']}",
                    "owner_declaration_id": declaration_id,
                    "placement": self.declaration_placement(declaration_id),
                    "declaration_id": {
                        "source_id": source_id,
                        "family": "method",
                        "qualified_name": f"{declaration['name']}.{method['name']}",
                        "ordinal": method_ordinal,
                        "content_digest": declaration_id["content_digest"],
                    },
                }
                for method_ordinal, method in enumerate(declaration["methods"], start=1)
            ]
            properties = [
                {
                    **property_definition,
                    "owner_declaration_id": declaration_id,
                    "placement": self.declaration_placement(declaration_id),
                    "origins": [
                        {
                            "kind": "field",
                            "placement": self.declaration_placement(declaration_id),
                            "line_start": 1,
                            "line_end": 1,
                        }
                    ],
                    "declaration_id": {
                        "source_id": source_id,
                        "family": "property",
                        "qualified_name": f"{declaration['name']}.{property_definition['name']}",
                        "ordinal": property_ordinal,
                        "content_digest": declaration_id["content_digest"],
                    },
                }
                for property_ordinal, property_definition in enumerate(declaration["properties"], start=1)
            ]
            declarations.append(
                {
                    **declaration,
                    "declaration_id": declaration_id,
                    "placement": self.file_placement(),
                    "inventory": self.member_inventory(),
                    "methods": methods,
                    "properties": properties,
                }
            )
        source_file["declarations"] = declarations
        callable_ids = {
            callable_definition["qualified_name"]: callable_definition["declaration_id"]
            for callable_definition in source_file["functions"]
        }
        source_file["calls"] = [
            {
                **call,
                "source_callable_id": callable_ids[call["source_callable_id"]],
                "target_callable_id": callable_ids[call["target_callable_id"]],
            }
            for call in source_file["calls"]
        ]
        return source_file

    def file_placement(self) -> dict[str, object]:
        return {
            "lexical_scope": {"kind": "file"},
            "namespace": {"kind": "none"},
        }

    def declaration_placement(self, owner: Mapping[str, object]) -> dict[str, object]:
        return {
            "lexical_scope": {"kind": "declaration", "declaration_id": owner},
            "namespace": {"kind": "none"},
        }

    def file_inventory(self) -> dict[str, object]:
        return self.inventory(
            (
                "declarations",
                "functions",
                "values",
                "callable_values",
                "anonymous_callables",
                "namespaces",
                "exports",
                "unresolved_methods",
                "callable_aliases",
                "member_relations",
            )
        )

    def member_inventory(self) -> dict[str, object]:
        return self.inventory(("methods", "abstract_methods", "properties", "signatures"))

    def inventory(self, fields: tuple[str, ...]) -> dict[str, object]:
        return {name: {"status": "complete", "limitations": []} for name in fields}

    def unsupported_type(self) -> dict[str, object]:
        return {
            "root": {"form": {"kind": "unsupported"}, "children": []},
            "limitations": [
                {
                    "node_path": [],
                    "reason": "unavailable_syntax",
                    "location": {"kind": "whole_slot"},
                    "syntax": {"kind": "unavailable"},
                }
            ],
        }

    def source_function(
        self,
        name: str,
        *,
        line_count: int,
        parameter_count: int,
        optional_parameter_count: int,
    ) -> dict[str, object]:
        return self.source_callable(
            name,
            kind="function",
            line_count=line_count,
            parameter_count=parameter_count,
            optional_parameter_count=optional_parameter_count,
        )

    def source_method(
        self,
        name: str,
        *,
        line_count: int,
        parameter_count: int,
        optional_parameter_count: int,
    ) -> dict[str, object]:
        return self.source_callable(
            name,
            kind="instance_method",
            line_count=line_count,
            parameter_count=parameter_count,
            optional_parameter_count=optional_parameter_count,
        )

    def source_callable(
        self,
        name: str,
        *,
        kind: str,
        line_count: int,
        parameter_count: int,
        optional_parameter_count: int,
    ) -> dict[str, object]:
        if optional_parameter_count > parameter_count:
            raise ValueError("optional parameter count exceeds parameter count")
        return {
            "name": name,
            "visibility": "public",
            "visibility_origin": "language_default",
            "visibility_convention": {"kind": "absent"},
            "modifiers": [],
            "declaration_annotations": [],
            "line_count": line_count,
            "qualified_name": name,
            "kind": kind,
            "line_start": 1,
            "line_end": line_count,
            "parameters": [
                {
                    "binding": {"kind": "named", "name": f"example_argument_{position}"},
                    "type": self.unsupported_type(),
                    "kind": "positional_or_named",
                    "default": {"kind": "authored", "expression": "None"}
                    if position > parameter_count - optional_parameter_count
                    else {"kind": "absent"},
                    "is_optional": position > parameter_count - optional_parameter_count,
                    "is_by_reference": False,
                }
                for position in range(1, parameter_count + 1)
            ],
            "return_type": self.unsupported_type(),
            "type_parameters": [],
            "role": "body",
            "overload": {"membership_kind": "standalone"},
            "decorators": [],
            "docstring": "",
        }

    def source_class(
        self,
        name: str,
        *,
        line_count: int,
        methods: tuple[Mapping[str, object], ...],
        properties: tuple[Mapping[str, object], ...],
    ) -> dict[str, object]:
        return {
            "name": name,
            "kind": "class",
            "visibility": "public",
            "visibility_origin": "language_default",
            "visibility_convention": {"kind": "absent"},
            "modifiers": [],
            "declaration_annotations": [],
            "line_count": line_count,
            "methods": list(methods),
            "abstract_methods": [],
            "signatures": [],
            "type_parameters": [],
            "payload": {"kind": "ordinary"},
            "properties": [
                {
                    "type": self.unsupported_type(),
                    "visibility": "public",
                    "visibility_origin": "language_default",
                    "visibility_convention": {"kind": "absent"},
                    "modifiers": [],
                    "member_kind": "instance",
                    "assigned_values": [{"kind": "unassigned", "expression": "", "reference": ""}],
                    **property_definition,
                }
                for property_definition in properties
            ],
        }

    def source_value(self, name: str, *, declaration_kind: str, scope: str) -> dict[str, object]:
        return {
            "name": name,
            "visibility": "public",
            "visibility_origin": "language_default",
            "visibility_convention": {"kind": "absent"},
            "modifiers": [],
            "line_count": 1,
            "declaration_kind": declaration_kind,
            "value_kind": "value_literal",
            "scope": scope,
        }

    def source_import(
        self,
        specifier: str,
        *,
        imported_name: str,
        is_aliased: bool,
        imported_symbols: tuple[Mapping[str, object], ...],
    ) -> dict[str, object]:
        return {
            "path": specifier,
            "is_relative": False,
            "normalized_path": specifier,
            "imported_name": imported_name,
            "is_aliased": is_aliased,
            "crossing_type": "module",
            "file_barrier_crossed": False,
            "statement_id": 1,
            "join_key": specifier,
            "uses_joined_import": True,
            "resolution": "external",
            "target_file_id": None,
            "imported_symbols": list(imported_symbols),
        }

    def source_export(self, name: str) -> dict[str, object]:
        return {
            "name": name,
            "local_name": name,
            "kind": "value",
            "crossing_type": "symbol",
            "path": "",
            "is_relative": False,
            "normalized_path": "",
            "is_reexport": False,
            "is_default": False,
            "is_aliased": False,
            "statement_id": 0,
            "binding": {"kind": "unresolved", "reason": "unobserved"},
        }

    def source_call(
        self,
        source_id: str,
        source_name: str,
        target_name: str,
        *,
        ordinal: int,
    ) -> dict[str, object]:
        return {
            "source_callable_id": source_name,
            "ordinal": ordinal,
            "target_callable_id": target_name,
            "source_id": source_id,
            "line": 1,
            "expression": target_name,
            "resolution": "resolved",
            "target_name": target_name,
        }
