from pydantic import Field

from ....values.models.value_model import ValueModel
from ..declarations.source_unresolved_target import SourceUnresolvedTarget
from .import_crossing_type import ImportCrossingType
from .import_specifier import ImportSpecifier
from .source_export_kind import SourceExportKind
from .source_resolved_export_binding import SourceResolvedExportBinding


class SourceExport(ValueModel):
    name: str = Field(description="Name observed in the source.")
    local_name: str = Field(description="Local source name bound to the exported name.")
    kind: SourceExportKind = Field(description="Discriminator identifying the represented variant.")
    crossing_type: ImportCrossingType = Field(description="Whether the reference crosses a source-file boundary.")
    path: ImportSpecifier = Field(description="Authored import or export path.")
    is_relative: bool = Field(description="Whether the authored path is relative.")
    normalized_path: ImportSpecifier = Field(description="Normalized import or export specifier used for resolution.")
    is_reexport: bool = Field(description="Whether this export forwards a name from another source.")
    is_default: bool = Field(description="Whether this binding represents the language default export.")
    is_aliased: bool = Field(description="Whether the binding supplies an explicit alias.")
    statement_id: int = Field(description="Identity grouping bindings emitted by one source statement.")
    binding: SourceResolvedExportBinding | SourceUnresolvedTarget = Field(
        discriminator="kind", description="Resolved exported declaration identities or the explicit unresolved state."
    )
