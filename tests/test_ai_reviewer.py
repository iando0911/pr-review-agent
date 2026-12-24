import json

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


def test_invalid_ai_url_becomes_a_failed_fallback() -> None:
    result = AIReviewer(api_key="x", model="demo", base_url="not-a-url").review(
        1, "title", [changed_file()], static_result=StaticAnalysisResult()
    )
    assert result.status == "failed"
