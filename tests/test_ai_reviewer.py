import json
from io import BytesIO
from urllib.error import HTTPError

from src.ai_reviewer import AIReviewer
from src.models import ChangedFile, StaticAnalysisResult


def changed_file() -> ChangedFile:
    return ChangedFile(
        filename="src/demo.py",
        status="modified",
        additions=2,
        deletions=1,
        patch="@@ -8 +8,2 @@\n-old = 1\n+query = request.args['q']\n+return query\n",
    )


def test_ai_json_only_keeps_issue_on_added_line() -> None:
    raw = json.dumps(
        {
            "issues": [
                {
                    "issue_type": "security",
                    "severity": "HIGH",
                    "filename": "src/demo.py",
                    "line": 8,
                    "reason": "輸入未驗證。",
                    "suggestion": "驗證輸入。",
                    "confidence": 0.9,
                },
                {
                    "issue_type": "security",
                    "severity": "HIGH",
                    "filename": "src/demo.py",
                    "line": 999,
                    "reason": "不存在的行。",
                    "suggestion": "不應出現。",
                    "confidence": 0.9,
                },
            ],
            "overall_confidence": 0.8,
        }
    )
    result = AIReviewer(api_key="x", model="demo").parse_response(raw, [changed_file()])
    assert result.status == "completed"
    assert len(result.issues) == 1
    assert result.issues[0].line == 8
    assert result.warning is not None


def test_ai_reviewer_redacts_secret_like_assignment() -> None:
    context = AIReviewer(api_key="x", model="demo")._build_context(
        [ChangedFile("a.py", "modified", 1, 0, "+api_key = 'not-for-ai'\n")]
    )
    assert "not-for-ai" not in context[0]["untrusted_diff"]
    assert "<REDACTED>" in context[0]["untrusted_diff"]


def test_ai_reviewer_redacts_google_key_in_free_text() -> None:
    fictional_key = "AIza" + "x" * 30
    assert fictional_key not in AIReviewer._redact(f"key in comment: {fictional_key}")


def test_invalid_ai_url_becomes_a_failed_fallback() -> None:
    result = AIReviewer(api_key="x", model="demo", base_url="not-a-url").review(
        1, "title", [changed_file()], static_result=StaticAnalysisResult()
    )
    assert result.status == "failed"


def test_http_401_diagnostics_never_expose_provider_message() -> None:
    secret = "fictional-secret-do-not-display"
    for field, code, expected in [
        ("code", "invalid_api_key", "金鑰無效"),
        ("type", "ip_not_authorized", "執行環境的 IP"),
        ("code", secret, "原因未能分類"),
    ]:
        body = json.dumps({"error": {field: code, "message": secret}}).encode()
        error = HTTPError("https://example.invalid", 401, "Unauthorized", {}, BytesIO(body))
        result = AIReviewer._safe_http_error(error)
        assert expected in result
        assert secret not in result


def test_http_401_diagnostic_handles_invalid_body() -> None:
    error = HTTPError("https://example.invalid", 401, "Unauthorized", {}, BytesIO(b"not json"))
    assert "原因未能分類" in AIReviewer._safe_http_error(error)


def test_http_429_diagnostics_use_only_safe_classifications() -> None:
    secret = "fictional-secret-do-not-display"
    for field, code, expected in [
        ("type", "insufficient_quota", "額度"),
        ("code", "credit_balance_exhausted", "餘額"),
        ("code", "rate_limit_exceeded", "頻率限制"),
        ("code", secret, "原因未能分類"),
    ]:
        body = json.dumps({"error": {field: code, "message": secret}}).encode()
        error = HTTPError("https://example.invalid", 429, "Too Many Requests", {}, BytesIO(body))
        result = AIReviewer._safe_http_error(error)
        assert expected in result
        assert secret not in result
