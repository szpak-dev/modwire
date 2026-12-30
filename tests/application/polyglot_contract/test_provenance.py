import hashlib
import subprocess
from collections import Counter

from ...support.code_map_fixture.discrepancy import Discrepancy
from ...support.code_map_fixture.language_capability_matrix.oracle.scenario_kind import ScenarioKind
from ...support.code_map_fixture.language_capability_matrix.values.names.scenario_id import ScenarioId
from ...support.code_map_fixture.matrix_report import ExtractionMatrixReport
from .base import PolyglotContractCase


class TestProvenance(PolyglotContractCase):
    def test_matrix_report_requires_complete_native_provenance_and_current_evidence(
        self, native_report: ExtractionMatrixReport
    ) -> None:
        report = native_report
        failures = [
            (language.value, case.value, item.subject, item.discrepancies, item.owner_issue)
            for language, cases in report.results.items()
            for case, items in cases.items()
            for item in items
            if not item.satisfied
        ]
        assert not failures
        assert report.conforms and report.regression_passes
        assert not report.reviewed_gaps
        assert report.obligations == self.contract.matrix.catalog.obligations
        assert (
            report.revision
            == subprocess.check_output(
                ("git", "show", "-s", "--format=%H", "HEAD"), cwd=self.repository, text=True
            ).strip()
        )
        paths = subprocess.check_output(
            ("git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"), cwd=self.repository
        ).split(b"\0")
        digest = hashlib.sha256()
        for name in sorted(set(paths)):
            file = self.repository / name.decode()
            if file.is_file():
                digest.update(b"\0".join((name, file.read_bytes(), b"")))
        assert report.workspace_digest == digest.hexdigest()
        assert report.runtime_requirements == self.contract.runtime_document()
        assert report.matrix_schema_version == self.contract.matrix.index.schema_version.root
        assert set(report.results) == set(self.contract.matrix.languages)
        historical = Counter[str]()
        for language, bundle in self.contract.matrix.languages.items():
            assert set(report.results[language]) == {binding.scenario for binding in bundle.scenarios}
            for binding in bundle.scenarios:
                observed = report.observations[language][binding.scenario]
                sources = {
                    m.authored.value.as_posix(): hashlib.sha256(
                        (self.contract.binding_root(binding) / m.authored.value).read_bytes()
                    ).hexdigest()
                    for m in binding.mappings
                }
                assert set(observed.extraction.files) == sources.keys()
                assert sorted(
                    (item.source_id, item.relative_path, item.content_digest)
                    for item in observed.extraction.manifest.sources
                ) == sorted((name, name, digest) for name, digest in sources.items())
                replay = self.contract.evaluate_binding(self.application, language, observed, binding)
                for scenario in bundle.contract.manifests.scenarios:
                    if self.contract.matrix.manifest_binding(language, scenario).scenario == binding.scenario:
                        for format in self.application.implementation_manifest_formats():
                            manifest = self.application.read_implementation_manifest(
                                self.application.implementation_manifest(observed, format)
                            )
                            replay += self.contract.evaluate_manifest(manifest, scenario, observed)
                assert replay == report.results[language][binding.scenario]
                historical[language.value] += sum(
                    item.owner_issue == 106
                    and item.subject.rsplit(":", 1)[-1]
                    in {key.value for key in self.contract.matrix.catalog.model_gaps}
                    for item in replay
                )
        assert historical == {"python": 6, "typescript": 9, "java": 7, "php": 6, "ruby": 5}
        assert "N/A" in report.table() and "Conformance: PASS" in report.table()
        self.assert_rejects_lost_evidence(report)
        self.assert_structural_evidence(report)

    def assert_rejects_lost_evidence(self, report: ExtractionMatrixReport) -> None:
        structural = ScenarioId("structural")
        language = next(iter(report.results))
        cases = report.results[language]
        items = cases[structural]
        altered = items[0].model_copy(update={"owner_issue": 95, "discrepancies": (Discrepancy.INCORRECT,)})
        for replacement in (
            (),
            items[1:],
            (items[0],) * len(items),
            (altered, *items[1:]),
            (items[0].model_copy(update={"actual": ""}), *items[1:]),
        ):
            attacked = report.model_copy(
                update={"results": {**report.results, language: {**cases, structural: replacement}}}
            )
            assert not attacked.conforms and not attacked.regression_passes
        for update in (
            {"results": {key: {} for key in report.results}},
            {"results": {key: {**values, structural: ()} for key, values in report.results.items()}},
            {"observations": {}},
            {"results": {key: value for key, value in report.results.items() if key != language}},
        ):
            damaged = report.model_copy(update=update)
            loaded = ExtractionMatrixReport.model_validate_json(damaged.model_dump_json())
            assert not loaded.conforms and not loaded.regression_passes
            assert "pass (bounded)" not in loaded.table()

    def assert_structural_evidence(self, report: ExtractionMatrixReport) -> None:
        case = ScenarioId("structural")
        catalog = self.contract.matrix.catalog
        expected = catalog.expected[case].root
        assert expected.kind is ScenarioKind.SOURCE_FACTS
        for language, observations in report.observations.items():
            native = observations[case]
            authored = {source: expected.sources[source] for source in native.extraction.files}
            claims = {item.subject: item for item in report.results[language][case]}
            for source, expectation in authored.items():
                for key, requirement in expectation.gaps.items():
                    subject = f"{source}:{catalog.model_gaps[key].conclusion}:{key}"
                    assert claims[subject].satisfied
                    assert requirement.observe(native.extraction.files[source]) == requirement.fields
                    missing = requirement.model_copy(update={"fields": {"example_missing": True}})
                    assert missing.observe(native.extraction.files[source]) == {}
