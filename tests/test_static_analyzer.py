from src.models import ChangedFile
from src.static_analyzer import StaticAnalyzer


def test_static_analyzer_reports_tool_execution_error(monkeypatch) -> None:
    def broken_run(command: list[str]):
        raise OSError("simulated unavailable tool")

    monkeypatch.setattr(StaticAnalyzer, "_run", staticmethod(broken_run))
    result = StaticAnalyzer().analyze([ChangedFile("safe.py", "added", 1, 0, content="value = 1\n")])
    assert any("Bandit 執行失敗" in warning for warning in result.warnings)
    assert any("Ruff 執行失敗" in warning for warning in result.warnings)


def test_static_analyzer_rejects_windows_path_escape() -> None:
    assert StaticAnalyzer._safe_relative_path(r"..\escape.py") is None
