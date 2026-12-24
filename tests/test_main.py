from src import main


def test_main_returns_error_when_pr_number_is_missing(monkeypatch) -> None:
    monkeypatch.delenv("PR_NUMBER", raising=False)
    assert main.run() == 2
