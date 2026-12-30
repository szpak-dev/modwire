import pytest

from modwire.application import (
    CodeMap,
    SourceTypeKind,
    SourceTypeLimitationKind,
)

from .base import ImportedMemberCase


class TestUncertainty(ImportedMemberCase):
    @pytest.mark.parametrize(
        "provider",
        ("ordinary", "ignored", "duplicate", "rebound", "cycle", "implicit"),
    )
    def test_unproven_export_never_borrows_a_matching_member_from_another_file(
        self, imported_control: CodeMap, provider: str
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(
            {
                "example_provider.py": self.source(f"providers/{provider}"),
                "example_bridge.py": self.source("example_bridge"),
                "example_decoy.py": self.source("providers/enum"),
                "example_consumer.py": self.source("external/example_consumer"),
            }
        )
        observed = self.observed(result)
        assert [node.form.kind for node in observed.root.children] == [SourceTypeKind.IMPORTED_MEMBER] * 2
        assert [(gap.node_path, gap.reason) for gap in observed.limitations] == [
            ((0,), SourceTypeLimitationKind.UNRESOLVED_MEMBER),
            ((1,), SourceTypeLimitationKind.UNRESOLVED_MEMBER),
        ]

    @pytest.mark.parametrize(
        "binding",
        ("assigned", "conflicting", "shadowed"),
    )
    def test_conflicting_bindings_do_not_authorize_an_import(self, imported_control: CodeMap, binding: str) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source(f"consumers/{binding}"),
            }
        )
        observed = self.observed(result)
        assert [node.form.kind for node in observed.root.children] == [SourceTypeKind.UNSUPPORTED] * 2
        assert [gap.node_path for gap in observed.limitations] == [(0,), (1,)]

    def test_wildcard_can_shadow_literal_itself_so_dotted_arguments_remain_names(
        self, imported_control: CodeMap
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_consumer.py": self.source("consumers/wildcard"),
            }
        )
        observed = self.observed(result)
        assert [(node.form.kind, node.form.name) for node in observed.root.children] == [
            (SourceTypeKind.NAMED, "ExampleMode.EXAMPLE_FIRST"),
            (SourceTypeKind.NAMED, "ExampleMode.EXAMPLE_LAST"),
        ]

    @pytest.mark.parametrize(
        "change",
        ("replaced", "deleted", "alias_replaced", "alias_deleted"),
    )
    def test_changed_module_attribute_cannot_prove_the_original_enum(
        self, imported_control: CodeMap, change: str
    ) -> None:
        if imported_control.producer.extractor.language != "python":
            self.assert_no_imported_evidence(imported_control)
            return
        result = self.scan(
            {
                "example_provider.py": self.source("providers/enum"),
                "example_other.py": self.source("providers/enum"),
                "example_consumer.py": self.source(f"consumers/{change}"),
            }
        )
        observed = self.observed(result)
        changed, unchanged = observed.root.children
        assert changed.form.kind is SourceTypeKind.UNSUPPORTED
        assert [gap.node_path for gap in observed.limitations] == [(0,)]
        assert unchanged.form == self.member(result, "example_other.py", "EXAMPLE_FIRST")
