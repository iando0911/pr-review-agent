"""可解釋、以靜態訊號為主的 0--100 PR 風險評分。"""

from __future__ import annotations

from collections import Counter
from typing import ClassVar

from .models import AIReviewResult, ChangedFile, RiskAssessment, StaticAnalysisResult


class RiskEngine:
    """將可驗證訊號轉成風險分數，AI 只佔 5%，不能單獨觸發安全閘門。"""

    WEIGHTS: ClassVar[dict[str, float]] = {
        "security_static": 0.40,
        "quality_static": 0.30,
        "change_scale": 0.15,
        "sensitive_files": 0.10,
        "ai_corroboration": 0.05,
    }
    SEVERITY_POINTS: ClassVar[dict[str, int]] = {"LOW": 10, "MEDIUM": 40, "HIGH": 75, "CRITICAL": 100}
    SENSITIVE_GROUPS: ClassVar[dict[str, tuple[str, ...]]] = {
        "authentication": ("auth", "permission", "role", "session", "oauth"),
        "ci_or_dependency": (".github/workflows/", "requirements", "pyproject.toml", "package-lock"),
        "infrastructure": ("docker", "terraform", "kubernetes", "deploy", "migration"),
    }

    @staticmethod
    def _severity_score(severities: list[str], per_item: dict[str, int]) -> float:
        return float(min(100, sum(per_item.get(value.upper(), 0) for value in severities)))

    def _sensitive_score(self, files: list[ChangedFile]) -> tuple[float, list[str]]:
        matched: list[str] = []
        paths = [file.filename.lower() for file in files]
        for group, terms in self.SENSITIVE_GROUPS.items():
            if any(any(term in path for term in terms) for path in paths):
                matched.append(group)
        return float(min(100, len(matched) * 50)), matched

    def assess(
        self,
        files: list[ChangedFile],
        static_result: StaticAnalysisResult,
        ai_result: AIReviewResult,
    ) -> RiskAssessment:
        bandit = [finding for finding in static_result.findings if finding.tool == "Bandit"]
        ruff = [finding for finding in static_result.findings if finding.tool == "Ruff"]
        security = self._severity_score([finding.severity for finding in bandit], self.SEVERITY_POINTS)
        quality_points = {"LOW": 18, "MEDIUM": 35, "HIGH": 50, "CRITICAL": 75}
        quality = self._severity_score([finding.severity for finding in ruff], quality_points)
        lines_changed = sum(file.additions + file.deletions for file in files)
        change_scale = float(min(100, round(lines_changed * 1.25)))
        sensitive, sensitive_groups = self._sensitive_score(files)
        ai_signal = self._severity_score([issue.severity for issue in ai_result.issues], self.SEVERITY_POINTS)

        components = {
            "security_static": security,
            "quality_static": quality,
            "change_scale": change_scale,
            "sensitive_files": sensitive,
            "ai_corroboration": ai_signal,
        }
        contributions = {
            name: round(components[name] * weight, 2) for name, weight in self.WEIGHTS.items()
        }
        score = round(sum(contributions.values()))
        reasons = [f"變更規模：{lines_changed} 行（訊號 {change_scale:.0f}/100）。"]
        if sensitive_groups:
            reasons.append("敏感範圍：" + "、".join(sensitive_groups) + "。")

        severity_counts = Counter(finding.severity.upper() for finding in bandit)
        ruff_count = len(ruff)
        # 保守安全閘門：由可重現的 Bandit 結果而非 AI 單獨觸發。
        if severity_counts["HIGH"] or severity_counts["CRITICAL"]:
            score = max(score, 60)
            reasons.append("Bandit 發現高嚴重度安全議題，套用至少 HIGH 的安全閘門。")
        if severity_counts["HIGH"] + severity_counts["CRITICAL"] >= 2:
            score = max(score, 80)
            reasons.append("Bandit 發現兩項以上高嚴重度安全議題，套用 CRITICAL 閘門。")
        if ruff_count >= 3:
            score = max(score, 30)
            reasons.append("Ruff 發現三項以上品質問題，套用至少 MEDIUM 的維護性閘門。")
        score = min(100, score)
        if score <= 29:
            level = "LOW"
        elif score <= 59:
            level = "MEDIUM"
        elif score <= 79:
            level = "HIGH"
        else:
            level = "CRITICAL"
        security_found = bool(bandit) or any(issue.issue_type == "security" for issue in ai_result.issues)
        quality_found = bool(ruff) or any(issue.issue_type in {"code-quality", "maintainability"} for issue in ai_result.issues)
        return RiskAssessment(
            score=score,
            level=level,
            components=components,
            contributions=contributions,
            reasons=reasons,
            security_found=security_found,
            quality_found=quality_found,
        )


def labels_for(assessment: RiskAssessment, ai_result: AIReviewResult) -> set[str]:
    """依本次結果重建 Agent 管理的標籤集合。"""

    labels = {f"risk: {assessment.level.lower()}"}
    if assessment.security_found:
        labels.add("security")
    if assessment.quality_found:
        labels.add("code-quality")
    if ai_result.status == "completed":
        labels.add("ai-reviewed")
    return labels
