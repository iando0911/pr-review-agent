from src.models import (
    AIReviewResult,
    ChangedFile,
    RiskAssessment,
    StaticAnalysisResult,
    StaticFinding,
)
from src.report_generator import MARKER, ReportGenerator


def test_report_contains_marker_score_and_verified_location() -> None:
    static = StaticAnalysisResult(
        findings=[
            StaticFinding(
                tool="Bandit",
                rule_id="B602",
                severity="HIGH",
                confidence="HIGH",
                message="subprocess shell=True",
                filename="demo.py",
                line=4,
            )
        ]
    )
    assessment = RiskAssessment(
        score=60,
        level="HIGH",
        components={
            "security_static": 75,
            "quality_static": 0,
            "change_scale": 5,
            "sensitive_files": 0,
            "ai_corroboration": 0,
        },
        contributions={
            "security_static": 30,
            "quality_static": 0,
            "change_scale": 0.75,
            "sensitive_files": 0,
            "ai_corroboration": 0,
        },
        reasons=["測試原因"],
        security_found=True,
        quality_found=False,
    )
    report = ReportGenerator().render(
        {"number": 7},
        [ChangedFile("demo.py", "modified", 4, 1)],
        static,
        AIReviewResult("unavailable", warning="AI 未設定"),
        assessment,
    )
    assert MARKER in report
    assert "60/100" in report
    assert "`demo.py:4`" in report
    assert "人工審查提醒" in report
