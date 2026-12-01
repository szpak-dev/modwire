from ..base_test import CliTestCase


class TestInitializationCleanup(CliTestCase):
    def test_force_replaces_configuration(self) -> None:
        self.write_files(self.fixture_files("behavioral/cli/initialization/04_cleanup/force_replaces_configuration"))
        result = self.run_cli(("init", "--force"))
        assert result.returncode == 0, result.stderr
        assert "Overwritten .modwire/architecture.yaml." in result.stdout
        assert self.application.load_configuration(self.workspace / ".modwire").shape.realms
