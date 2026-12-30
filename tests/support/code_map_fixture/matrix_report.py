import hashlib

from modwire.application import CodeMap, ModwireApplication

from .claim_result import ClaimResult
from .conclusion import Conclusion
from .discrepancy import Discrepancy
from .fixture_model import FixtureModel
from .language_capability_matrix.oracle.documents.extraction_obligation import ExtractionObligation
from .language_capability_matrix.values.names.language_id import LanguageId
from .language_capability_matrix.values.names.scenario_id import ScenarioId


class ExtractionMatrixReport(FixtureModel):
    revision: str
    workspace_digest: str
    matrix_schema_version: int
    runtime_requirements: str
    obligations: dict[Conclusion, ExtractionObligation]
    required_sources: dict[LanguageId, dict[ScenarioId, tuple[str, ...]]]
    result_digests: dict[LanguageId, dict[ScenarioId, str]]
    results: dict[LanguageId, dict[ScenarioId, tuple[ClaimResult, ...]]]
    observations: dict[LanguageId, dict[ScenarioId, CodeMap]]
    equivalence_cases: frozenset[ScenarioId]
    reviewed_gaps: dict[str, str]

    def complete_languages(self) -> set[LanguageId]:
        languages = {LanguageId(name) for name in ModwireApplication.create().supported_languages()}
        if (
            set(self.obligations) != set(Conclusion) - {Conclusion.CONTRACT}
            or any(
                set(inventory) != languages
                for inventory in (self.results, self.observations, self.required_sources, self.result_digests)
            )
            or any(set(obligation.languages) != languages for obligation in self.obligations.values())
        ):
            return set()
        return {language for language in languages if self.has_evidence(language)}

    def has_evidence(self, language: LanguageId) -> bool:
        required = self.required_sources[language]
        results = self.results[language]
        observed = self.observations[language]
        digests = self.result_digests[language]
        if not required or not (required.keys() == results.keys() == observed.keys() == digests.keys()):
            return False
        for case, sources in required.items():
            code_map = observed[case]
            items = results[case]
            if (
                not sources
                or code_map.language != language.value
                or sorted(code_map.extraction.files) != sorted(sources)
            ):
                return False
            if not items or not all(
                item.subject.strip() and item.expected.strip() and item.actual.strip() and item.conclusions
                for item in items
            ):
                return False
            if (
                digests[case]
                != hashlib.sha256(b"\n".join(item.model_dump_json().encode() for item in items)).hexdigest()
            ):
                return False
        for conclusion, obligation in self.obligations.items():
            scope = obligation.languages[language]
            evidence = {
                case
                for case, items in results.items()
                if case not in self.equivalence_cases and any(conclusion in item.conclusions for item in items)
            }
            if scope.applicable:
                if not scope.evidence or not set(scope.evidence) <= evidence:
                    return False
            elif evidence:
                return False
        return True

    @property
    def conforms(self) -> bool:
        return (
            bool(self.results)
            and self.complete_languages() == set(self.results)
            and all(
                result.satisfied
                for scenarios in self.results.values()
                for results in scenarios.values()
                for result in results
            )
        )

    @property
    def regression_passes(self) -> bool:
        if self.complete_languages() != set(self.results):
            return False
        used: set[str] = set()
        for language, scenarios in self.results.items():
            for case, results in scenarios.items():
                for result in results:
                    if result.satisfied:
                        continue
                    if set(result.discrepancies) & {
                        Discrepancy.FALSE_SUPPORT,
                        Discrepancy.FALSE_COMPLETENESS,
                        Discrepancy.UNASSESSED,
                        Discrepancy.INVALID_EVIDENCE,
                        Discrepancy.EXTRACTION_FAILURE,
                    }:
                        return False
                    key = f"{language.value}:{case.value}:{result.subject}"
                    digest = hashlib.sha256(result.model_dump_json().encode()).hexdigest()
                    if key not in self.reviewed_gaps or self.reviewed_gaps[key] != digest:
                        return False
                    used.add(key)
        return bool(self.results) and used == set(self.reviewed_gaps)

    def table(self) -> str:
        complete = self.complete_languages()
        languages = tuple(LanguageId(name) for name in ModwireApplication.create().supported_languages())
        rows = [
            "| Obligation | " + " | ".join(language.value for language in languages) + " |",
            "| --- | " + " | ".join("---" for _ in languages) + " |",
        ]
        for conclusion, obligation in self.obligations.items():
            cells: list[str] = []
            for language in languages:
                results = tuple(
                    result
                    for case, items in self.results.get(language, {}).items()
                    if case not in self.equivalence_cases
                    for result in items
                    if conclusion in result.conclusions
                )
                failures = sorted({item.value for result in results for item in result.discrepancies})
                cells.append(
                    ", ".join(failures)
                    if failures
                    else (
                        "N/A"
                        if language in obligation.languages and not obligation.languages[language].applicable
                        else "pass (bounded)"
                        if language in complete and results
                        else "unassessed"
                    )
                )
            rows.append("| " + " | ".join((conclusion.value, *cells)) + " |")
        rows.extend(
            (
                "",
                f"Conformance: {'PASS' if self.conforms else 'FAIL'}",
                f"Regression: {'PASS' if self.regression_passes else 'FAIL'}",
                "",
            )
        )
        for language, scenarios in self.results.items():
            for case, results in scenarios.items():
                for result in results:
                    if not result.satisfied:
                        failures = ", ".join(item.value for item in result.discrepancies)
                        rows.append(
                            f"- {language.value}/{case.value}: {result.subject}: "
                            f"{failures}; owner #{result.owner_issue}"
                        )
        return "\n".join(rows)
