"""GitHub Actions 的 PR 審查入口點。"""

from __future__ import annotations

import json
import os
import sys
from pathlib import PurePosixPath

from .ai_reviewer import AIReviewer
from .github_client import GitHubAPIError, GitHubClient
from .models import ChangedFile
from .report_generator import ReportGenerator
from .risk_engine import RiskEngine, labels_for
from .static_analyzer import StaticAnalyzer


def _is_python_source(filename: str) -> bool:
    return PurePosixPath(filename).suffix == ".py"


def _hydrate_python_sources(client: GitHubClient, files: list[ChangedFile], head_sha: str) -> list[str]:
    """從 API 取得待掃描內容，失敗保留給 StaticAnalyzer 報告為 warning。"""

    warnings: list[str] = []
    for changed in files:
        if changed.status == "removed" or not _is_python_source(changed.filename):
            continue
        try:
            changed.content = client.get_file_content(changed.filename, head_sha)
        except GitHubAPIError as exc:
            warnings.append(f"取得 {changed.filename} 失敗：{exc}")
    return warnings


def run() -> int:
    token = os.getenv("GITHUB_TOKEN", "")
    repository = os.getenv("GITHUB_REPOSITORY", "")
    number_text = os.getenv("PR_NUMBER", "")
    if not number_text.isdigit() or int(number_text) <= 0:
        print("PR_NUMBER 必須是正整數。", file=sys.stderr)
        return 2
    try:
        client = GitHubClient(token=token, repository=repository)
        number = int(number_text)
        pr = client.get_pull_request(number)
        files = client.get_pull_request_files(number)
        hydration_warnings = _hydrate_python_sources(client, files, pr["head"]["sha"])
        static_result = StaticAnalyzer().analyze(files)
        static_result.warnings.extend(hydration_warnings)
        ai_result = AIReviewer().review(number, str(pr.get("title", "")), files, static_result)
        assessment = RiskEngine().assess(files, static_result, ai_result)
        desired_labels = labels_for(assessment, ai_result)
        report = ReportGenerator().render(pr, files, static_result, ai_result, assessment)
        client.sync_labels(number, desired_labels)
        comment_action = client.upsert_review_comment(number, report)
        print(
            json.dumps(
                {
                    "pr": number,
                    "score": assessment.score,
                    "level": assessment.level,
                    "labels": sorted(desired_labels),
                    "comment": comment_action,
                    "ai_status": ai_result.status,
                },
                ensure_ascii=False,
            )
        )
        return 0
    except (GitHubAPIError, ValueError, KeyError) as exc:
        print(f"PR 審查失敗：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(run())
