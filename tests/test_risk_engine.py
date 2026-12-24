from src.models import AIReviewResult, ChangedFile, StaticAnalysisResult, StaticFinding
from src.risk_engine import RiskEngine, labels_for


def finding(tool: str, severity: str = "LOW") -> StaticFinding:
    return StaticFinding(
        tool=tool,
        rule_id="T001",
        severity=severity,
        confidence="HIGH",
        message="test finding",
        filename="app.py",
        line=3,
    )


def test_low_risk_safe_small_change() -> None:
    assessment = RiskEngine().assess(
        [ChangedFile("app.py", "modified", 2, 1)], StaticAnalysisResult(), AIReviewResult("unavailable")
    )
    assert assessment.level == "LOW"
    assert assessment.score < 30


def test_repeated_quality_findings_are_at_least_medium() -> None:
    static = StaticAnalysisResult(findings=[finding("Ruff") for _ in range(3)])
    assessment = RiskEngine().assess(
        [ChangedFile("app.py", "modified", 5, 2)], static, AIReviewResult("unavailable")
    )
    assert assessment.score >= 30
    assert assessment.level == "MEDIUM"
    assert "code-quality" in labels_for(assessment, AIReviewResult("unavailable"))


def test_high_bandit_finding_activates_safety_gate() -> None:
    static = StaticAnalysisResult(findings=[finding("Bandit", "HIGH")])
    assessment = RiskEngine().assess(
        [ChangedFile("worker.py", "modified", 4, 0)], static, AIReviewResult("unavailable")
    )
    assert assessment.score >= 60
    assert assessment.level == "HIGH"
    assert "security" in labels_for(assessment, AIReviewResult("unavailable"))


def test_two_high_security_findings_are_critical() -> None:
    static = StaticAnalysisResult(findings=[finding("Bandit", "HIGH"), finding("Bandit", "HIGH")])
    assessment = RiskEngine().assess(
        [ChangedFile("worker.py", "modified", 4, 0)], static, AIReviewResult("unavailable")
    )
    assert assessment.score >= 80
    assert assessment.level == "CRITICAL"
