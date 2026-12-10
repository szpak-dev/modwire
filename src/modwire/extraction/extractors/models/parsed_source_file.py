from typing import Annotated

from pydantic import Field

from ....shared.code.models.callables.source_anonymous_callable import SourceAnonymousCallable
from ....shared.code.models.callables.source_call import SourceCall
from ....shared.code.models.callables.source_callable_alias import SourceCallableAlias
from ....shared.code.models.callables.source_callable_value import SourceCallableValue
from ....shared.code.models.callables.source_function import SourceFunction
from ....shared.code.models.callables.source_unresolved_method import SourceUnresolvedMethod
from ....shared.code.models.declarations.source_declaration import SourceDeclaration
from ....shared.code.models.declarations.source_declaration_relation import SourceDeclarationRelation
from ....shared.code.models.declarations.source_member_relation import SourceMemberRelation
from ....shared.code.models.declarations.source_namespace import SourceNamespace
from ....shared.code.models.declarations.source_property_candidate_relation import SourcePropertyCandidateRelation
from ....shared.code.models.inventories.file_inventory_coverage import FileInventoryCoverage
from ....shared.code.models.sources.source_export import SourceExport
from ....shared.code.models.sources.source_import import SourceImport
from ....shared.code.models.values.source_value import SourceValue
from ....shared.values.models.value_model import ValueModel


class ParsedSourceFile(ValueModel):
    callable_aliases: list[SourceCallableAlias]
    member_relations: list[
        Annotated[SourceMemberRelation | SourcePropertyCandidateRelation, Field(discriminator="kind")]
    ]
    inventory: FileInventoryCoverage
    unresolved_methods: list[SourceUnresolvedMethod]
    imports: list[SourceImport] = Field(default_factory=list[SourceImport])
    exports: list[SourceExport] = Field(default_factory=list[SourceExport])
    namespaces: list[SourceNamespace] = Field(default_factory=list[SourceNamespace])
    declarations: list[SourceDeclaration] = Field(default_factory=list[SourceDeclaration])
    functions: list[SourceFunction] = Field(default_factory=list[SourceFunction])
    values: list[SourceValue] = Field(default_factory=list[SourceValue])
    callable_values: list[SourceCallableValue] = Field(default_factory=list[SourceCallableValue])
    anonymous_callables: list[SourceAnonymousCallable] = Field(default_factory=list[SourceAnonymousCallable])
    calls: list[SourceCall] = Field(default_factory=list[SourceCall])
    declaration_relations: list[SourceDeclarationRelation] = Field(default_factory=list[SourceDeclarationRelation])
    line_count: int = 0
    code_line_count: int = 0
    public_symbol_count: int = 0
