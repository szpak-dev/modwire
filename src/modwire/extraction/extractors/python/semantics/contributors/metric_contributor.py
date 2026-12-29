from dataclasses import dataclass

from wireup import injectable

from ......shared.code.models.declarations.source_scope_kind import SourceScopeKind
from ......shared.code.models.declarations.source_visibility import SourceVisibility
from ......shared.code.models.declarations.source_visibility_convention_kind import SourceVisibilityConventionKind
from ...observations.source_context import PythonSourceContext
from ...observations.source_observation import PythonSourceObservation
from ..catalog import PythonSemanticCatalog
from ..contribution import PythonSemanticContribution
from ..reader import PythonSemanticContributor


@injectable(as_type=PythonSemanticContributor, qualifier="100-metric")
@dataclass(frozen=True)
class MetricSemanticContributor(PythonSemanticContributor):
    @property
    def order(self) -> int:
        return 100

    def contribute(
        self,
        observation: PythonSourceObservation,
        catalog: PythonSemanticCatalog,
        context: PythonSourceContext,
    ) -> PythonSemanticContribution:
        public_classes = sum(
            1
            for declaration in catalog.declarations
            if (
                declaration.placement.lexical_scope.kind is SourceScopeKind.FILE
                and declaration.visibility_convention.kind is SourceVisibilityConventionKind.NAMING
                and declaration.visibility_convention.value is SourceVisibility.PUBLIC
                and not declaration.name.startswith("_")
            )
        )
        public_functions = sum(
            1
            for function in catalog.functions
            if function.placement.lexical_scope.kind is SourceScopeKind.FILE
            and function.visibility_convention.kind is SourceVisibilityConventionKind.NAMING
            and function.visibility_convention.value is SourceVisibility.PUBLIC
            and not function.name.startswith("_")
        )
        lines = context.content.splitlines()
        code_line_count = 0
        for line in lines:
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                code_line_count += 1
        return PythonSemanticContribution(
            line_count=len(lines),
            code_line_count=code_line_count,
            public_symbol_count=public_classes + public_functions,
        )
