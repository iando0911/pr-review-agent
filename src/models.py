"""跨模組共用的資料模型；所有模型都只描述已觀測到的資料。"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class ChangedFile:
    """GitHub PR Files API 回傳的一個變更檔案。"""

    filename: str
    status: str
    additions: int
    deletions: int
    patch: str = ""
    content: str | None = None

    def added_lines(self) -> set[int]:
        """從 unified diff 找出可讓 AI 引用的新增行號。

        GitHub 的 patch 若被截斷，仍只接受其中明確出現的行號；這可避免
        AI 對不存在或未變更的行號提出評論。
        """

        line_numbers: set[int] = set()
        new_line: int | None = None
        hunk_pattern = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
        for diff_line in self.patch.splitlines():
            hunk = hunk_pattern.match(diff_line)
            if hunk:
                new_line = int(hunk.group(1))
                continue
            if new_line is None:
                continue
            if diff_line.startswith("+") and not diff_line.startswith("+++"):
                line_numbers.add(new_line)
                new_line += 1
            elif diff_line.startswith("-") and not diff_line.startswith("---"):
                continue
            elif diff_line.startswith(" "):
                new_line += 1
        return line_numbers


@dataclass(slots=True)
class StaticFinding:
    tool: str
    rule_id: str
    severity: str
    confidence: str
    message: str
    filename: str
    line: int | None
    code: str = ""


@dataclass(slots=True)
class StaticAnalysisResult:
    findings: list[StaticFinding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    scanned_files: list[str] = field(default_factory=list)


@dataclass(slots=True)
class AIssue:
    issue_type: str
    severity: str
    filename: str
    line: int
    reason: str
    suggestion: str
    confidence: float


@dataclass(slots=True)
class AIReviewResult:
    status: str
    issues: list[AIssue] = field(default_factory=list)
    overall_confidence: float | None = None
    warning: str | None = None


@dataclass(slots=True)
class RiskAssessment:
    score: int
    level: str
    components: dict[str, float]
    contributions: dict[str, float]
    reasons: list[str]
    security_found: bool
    quality_found: bool

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)
