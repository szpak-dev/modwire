from ..base_test import CliTestCase


class TestInitializationInterruption(CliTestCase):
    def test_preserves_existing_configuration(self) -> None:
        self.write_files(
            self.fixture_files("behavioral/cli/initialization/03_interruption/preserves_existing_configuration")
        )
        result = self.run_cli(("init",))
        assert result.returncode == 0, result.stderr
        assert "Preserved .modwire/architecture.yaml." in result.stdout
        assert (self.workspace / ".modwire/architecture.yaml").read_text() == "example_custom: true\n"
