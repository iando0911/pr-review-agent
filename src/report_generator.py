"""將已驗證的結果轉為可更新的 Pull Request Markdown 留言。"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import PurePosixPath

from .models import AIReviewResult, ChangedFile, RiskAssessment, StaticAnalysisResult, StaticFinding
from .risk_engine import RiskEngine

MARKER = "<!-- pr-review-agent -->"


def _clean(value: object) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def _table_rows(findings: Iterable[StaticFinding]) -> list[str]:
    rows = []
    for finding in list(findings)[:30]:
        location = f"`{_clean(finding.filename)}:{finding.line or '?'}`"
        rows.append(
            f"| {finding.tool} `{_clean(finding.rule_id)}` | {finding.severity} | {location} | {_clean(finding.message)} |"
        )
    return rows


class ReportGenerator:
    """報告只呈現靜態工具或行號驗證後的 AI 資料。"""

    def render(
        self,
        pr: dict[str, object],
        files: list[ChangedFile],
        static_result: StaticAnalysisResult,
        ai_result: AIReviewResult,
        assessment: RiskAssessment,
    ) -> str:
        total_changed = sum(file.additions + file.deletions for file in files)
        issue_count = len(static_result.findings) + len(ai_result.issues)
        modules = sorted(
            {str(PurePosixPath(file.filename).parent) for file in files if str(PurePosixPath(file.filename).parent) != "."}
        )
        module_text = "、".join(f"`{_clean(module)}`" for module in modules) if modules else "根目錄"
        lines = [
            MARKER,
            "## 🤖 PR 自動審查與風險報告",
            "",
            f"> PR #{pr.get('number', '?')}｜風險分數：**{assessment.score}/100**｜風險等級：**{assessment.level}**",
            "",
            "| 項目 | 結果 |",
            "| --- | --- |",
            f"| 變更檔案 / 行數 | {len(files)} 個 / +{sum(f.additions for f in files)} −{sum(f.deletions for f in files)}（共 {total_changed}） |",
            f"| 受影響模組 | {module_text} |",
            f"| 已驗證問題數 | {issue_count}（靜態 {len(static_result.findings)}、AI {len(ai_result.issues)}） |",
            f"| AI 狀態 | {ai_result.status} |",
            "",
            "### 靜態分析結果",
        ]
        if static_result.findings:
            lines.extend(["| 工具 / 規則 | 嚴重度 | 位置 | 說明 |", "| --- | --- | --- | --- |"])
            lines.extend(_table_rows(static_result.findings))
        else:
            lines.append("未發現 Bandit 或 Ruff 可回報的問題。")
        if static_result.warnings:
            lines.extend(["", "靜態分析提醒："])
            lines.extend(f"- {_clean(warning)}" for warning in static_result.warnings)

        lines.extend(["", "### AI 輔助審查"])
        if ai_result.status == "completed":
            if ai_result.issues:
                lines.extend(["| 類型 / 嚴重度 | 已驗證位置 | 原因與建議 |", "| --- | --- | --- |"])
                for issue in ai_result.issues:
                    lines.append(
                        f"| {issue.issue_type} / {issue.severity} | `{_clean(issue.filename)}:{issue.line}` | "
                        f"{_clean(issue.reason)}<br>建議：{_clean(issue.suggestion)} |"
                    )
                confidence = "未知" if ai_result.overall_confidence is None else f"{ai_result.overall_confidence:.0%}"
                lines.append(f"\nAI 自評信心：{confidence}（僅供輔助）。")
            else:
                lines.append("AI 未提出通過檔案與新增行號驗證的問題。")
        else:
            lines.append("AI 分析未執行或失敗；本次結論僅依靜態分析與規則式評分。")
        if ai_result.warning:
            lines.append(f"- {_clean(ai_result.warning)}")

        lines.extend(["", "### 可解釋風險評分"])
        lines.extend(["| 訊號 | 原始值 | 權重 | 貢獻分數 |", "| --- | ---: | ---: | ---: |"])
        labels = {
            "security_static": "Bandit 安全性",
            "quality_static": "Ruff 程式碼品質",
            "change_scale": "變更規模",
            "sensitive_files": "敏感檔案",
            "ai_corroboration": "AI 交叉佐證",
        }
        for name, weight in RiskEngine.WEIGHTS.items():
            lines.append(
                f"| {labels[name]} | {assessment.components[name]:.0f}/100 | {weight:.0%} | {assessment.contributions[name]:.2f} |"
            )
        weighted = round(sum(assessment.contributions.values()))
        lines.append(f"\n加權總分四捨五入為 **{weighted}**；套用閘門後的最終分數為 **{assessment.score}**。")
        lines.extend(f"- {_clean(reason)}" for reason in assessment.reasons)
        lines.extend(
            [
                "",
                "### 人工審查提醒",
                "- 請人工確認商業邏輯、測試覆蓋、權限設計與部署影響；此 Agent 不能取代 code review。",
                "- AI 只接收已限長與遮罩的 diff；其輸出必須通過檔案與新增行號驗證才會顯示。",
            ]
        )
        return "\n".join(lines) + "\n"
