from typing import Literal

from pydantic import Field

from modwire.application import FileId, ScanPolicy

from ....fixture_model import FixtureModel
from ...values.names.identifier import Identifier
from ...values.names.language_id import LanguageId
from ...values.paths.document_path import RepositoryDocumentPath
from ..scenario_kind import ScenarioKind
from .language_applicability import LanguageApplicability


class ScenarioSourceFactsDocument(FixtureModel):
    kind: Literal[ScenarioKind.SOURCE_FACTS]
    sources: dict[FileId, RepositoryDocumentPath] = Field(min_length=1)
    policy: ScanPolicy
    features: dict[Identifier, dict[LanguageId, LanguageApplicability]]
