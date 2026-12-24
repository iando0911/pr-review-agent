from typing import Any

from src.github_client import GitHubClient


def test_sync_labels_removes_old_managed_labels_and_adds_new(monkeypatch) -> None:
    client = GitHubClient("test-token", "octo/demo")
    calls: list[tuple[str, str, Any]] = []

    def fake_request(method: str, path: str, payload: Any = None) -> Any:
        calls.append((method, path, payload))
        if method == "GET" and path.endswith("/issues/9/labels"):
            return [{"name": "risk: low"}, {"name": "security"}, {"name": "keep-me"}]
        return None

    monkeypatch.setattr(client, "_request", fake_request)
    monkeypatch.setattr(client, "ensure_label", lambda name: None)
    client.sync_labels(9, {"risk: high", "code-quality"})
    deleted = [path for method, path, _ in calls if method == "DELETE"]
    added = [payload for method, path, payload in calls if method == "POST" and path.endswith("/issues/9/labels")]
    assert any("risk%3A%20low" in path for path in deleted)
    assert any("security" in path for path in deleted)
    assert added == [{"labels": ["code-quality", "risk: high"]}]


def test_upsert_does_not_try_to_edit_a_human_marker_comment(monkeypatch) -> None:
    client = GitHubClient("test-token", "octo/demo")
    calls: list[tuple[str, str, Any]] = []

    def fake_request(method: str, path: str, payload: Any = None) -> Any:
        calls.append((method, path, payload))
        if method == "GET" and "/comments?" in path:
            return [{"id": 11, "body": "<!-- pr-review-agent --> human text", "user": {"login": "student"}}]
        return None

    monkeypatch.setattr(client, "_request", fake_request)
    action = client.upsert_review_comment(3, "<!-- pr-review-agent --> agent report")
    assert action == "created"
    assert not any(method == "PATCH" for method, _, _ in calls)
    assert any(method == "POST" and path.endswith("/issues/3/comments") for method, path, _ in calls)
