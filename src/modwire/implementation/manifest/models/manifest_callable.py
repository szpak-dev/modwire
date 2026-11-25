from typing import Annotated

from pydantic import Field

from ....shared.code.models.callables.source_callable_kind import SourceCallableKind
from ....shared.code.models.callables.source_callable_role import SourceCallableRole
from ....shared.code.models.callables.source_overload_group_identity import SourceOverloadGroupIdentity
from ....shared.code.models.callables.source_standalone_callable import SourceStandaloneCallable
from ....shared.code.models.declarations.declaration_identity import DeclarationIdentity
from ....shared.values.models.value_model import ValueModel


class ManifestCallable(ValueModel):
    symbol_id: DeclarationIdentity
    callable_kind: SourceCallableKind
    role: SourceCallableRole
    overload: Annotated[SourceStandaloneCallable | SourceOverloadGroupIdentity, Field(discriminator="membership_kind")]
