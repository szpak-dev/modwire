from typing import Literal

from pydantic import Field

from modwire.application import FileId, ScanPolicy

from ...fixture_model import FixtureModel
from ..values.names.identifier import Identifier
from ..values.names.language_id import LanguageId
from .documents.language_applicability import LanguageApplicability
from .scenario_kind import ScenarioKind
from .source_facts import SourceFactExpectation


class SourceFactsExpectation(FixtureModel):
    kind: Literal[ScenarioKind.SOURCE_FACTS]
    sources: dict[FileId, SourceFactExpectation] = Field(min_length=1)
    policy: ScanPolicy
    features: dict[Identifier, dict[LanguageId, LanguageApplicability]]
