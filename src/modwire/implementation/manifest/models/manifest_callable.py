from typing import Annotated

from pydantic import Field

from ....shared.code.models.callables.source_callable_kind import SourceCallableKind
from ....shared.code.models.callables.source_callable_role import SourceCallableRole
from ....shared.code.models.callables.source_overload_group_identity import SourceOverloadGroupIdentity
from ....shared.code.models.callables.source_standalone_callable import SourceStandaloneCallable
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.code.models.declarations.source_file_scope import SourceFileScope
from ....shared.code.models.declarations.source_placement import SourcePlacement
from ....shared.code.models.declarations.source_resolved_target import SourceResolvedTarget
from ....shared.code.models.declarations.source_unresolved_target import SourceUnresolvedTarget
from ....shared.values.models.value_model import ValueModel


class ManifestCallable(ValueModel):
    symbol_id: DeclarationIdentity = Field(description="Identity of the callable symbol.")
    callable_kind: SourceCallableKind = Field(description="Language-neutral callable category.")
    role: SourceCallableRole = Field(description="Role of this observation in its owning declaration.")
    overload: Annotated[
        SourceStandaloneCallable | SourceOverloadGroupIdentity, Field(discriminator="membership_kind")
    ] = Field(description="Standalone state or exact overload-group identity.")
    owner: Annotated[SourceFileScope | SourceResolvedTarget | SourceUnresolvedTarget, Field(discriminator="kind")] = (
        Field(description="Observed owning scope or declaration resolution state.")
    )
    placement: SourcePlacement = Field(description="Lexical scope and namespace membership of this observation.")
    name: str = Field(description="Name observed in the source.")
