from pydantic import Field

from ....values.models.value_model import ValueModel
from ..dependencies.source_dependency_resolution import SourceDependencyResolution
from .file_id import FileId
from .import_crossing_type import ImportCrossingType
from .import_specifier import ImportSpecifier
from .source_imported_symbol import SourceImportedSymbol


class SourceImport(ValueModel):
    path: ImportSpecifier = Field(description="Authored import or export path.")
    is_relative: bool = Field(description="Whether the authored path is relative.")
    normalized_path: ImportSpecifier = Field(description="Normalized import or export specifier used for resolution.")
    imported_name: str = Field(description="Name requested from the imported source.")
    is_aliased: bool = Field(description="Whether the binding supplies an explicit alias.")
    crossing_type: ImportCrossingType = Field(description="Whether the reference crosses a source-file boundary.")
    file_barrier_crossed: bool = Field(description="Whether this import crosses a file boundary.")
    statement_id: int = Field(description="Identity grouping bindings emitted by one source statement.")
    join_key: str = Field(description="Key connecting import observations from the same joined statement.")
    uses_joined_import: bool = Field(description="Whether resolution uses the joined import representation.")
    resolution: SourceDependencyResolution = Field(
        default=SourceDependencyResolution.UNRESOLVED,
        description="Resolution state of the observed dependency or call.",
    )
    target_file_id: FileId | None = Field(
        default=None, description="Resolved target source file identity, or None when unresolved."
    )
    imported_symbols: list[SourceImportedSymbol] = Field(
        default_factory=list[SourceImportedSymbol], description="Symbols selected by this import statement."
    )
