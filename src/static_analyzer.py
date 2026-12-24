"""以 Bandit 與 Ruff 分析暫存的 PR 檔案，從不執行其中程式碼。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

from .models import ChangedFile, StaticAnalysisResult, StaticFinding


class StaticAnalyzer:
    """僅掃描本次變更的 Python 原始碼，工具缺席時保留可讀警告。"""

    MAX_FILE_BYTES = 300_000

    @staticmethod
    def _safe_relative_path(filename: str) -> Path | None:
        path = PurePosixPath(filename)
        # GitHub 傳回 POSIX 路徑；拒絕 Windows 分隔符，避免在不同 runner 上跳脫暫存目錄。
        if "\\" in filename or path.is_absolute() or ".." in path.parts or not path.parts:
            return None
        return Path(*path.parts)

    def _prepare_files(self, root: Path, files: list[ChangedFile], result: StaticAnalysisResult) -> None:
        for changed in files:
            if changed.status == "removed" or not changed.filename.endswith(".py"):
                continue
            if changed.content is None:
                result.warnings.append(f"無法取得 {changed.filename}，略過靜態分析。")
                continue
            encoded = changed.content.encode("utf-8")
            if len(encoded) > self.MAX_FILE_BYTES:
                result.warnings.append(f"{changed.filename} 超過 300 KB，略過靜態分析。")
                continue
            relative = self._safe_relative_path(changed.filename)
            if relative is None:
                result.warnings.append(f"不安全的檔案路徑，略過：{changed.filename}")
                continue
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(changed.content, encoding="utf-8")
            result.scanned_files.append(changed.filename)

    @staticmethod
    def _relative_filename(root: Path, tool_filename: str) -> str:
        try:
            return Path(tool_filename).resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            return Path(tool_filename).name

    @staticmethod
    def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, capture_output=True, text=True, check=False, timeout=60)

    def _run_bandit(self, root: Path, result: StaticAnalysisResult) -> None:
        completed = self._run([sys.executable, "-m", "bandit", "-r", str(root), "-f", "json", "-q"])
        if completed.returncode not in (0, 1) or not completed.stdout.strip():
            result.warnings.append("Bandit 執行失敗：" + (completed.stderr.strip()[:200] or "沒有 JSON 輸出"))
            return
        try:
            payload = json.loads(completed.stdout or "{}")
        except json.JSONDecodeError:
            result.warnings.append(
                "Bandit 未能執行（請執行 pip install -r requirements.txt）："
                + (completed.stderr.strip()[:200] or "沒有 JSON 輸出")
            )
            return
        for item in payload.get("results", []):
            result.findings.append(
                StaticFinding(
                    tool="Bandit",
                    rule_id=item.get("test_id", "B???"),
                    severity=item.get("issue_severity", "LOW").upper(),
                    confidence=item.get("issue_confidence", "UNKNOWN").upper(),
                    message=item.get("issue_text", "Bandit 發現安全性議題"),
                    filename=self._relative_filename(root, item.get("filename", "")),
                    line=item.get("line_number"),
                    code=(item.get("code") or "").strip(),
                )
            )

    def _run_ruff(self, root: Path, result: StaticAnalysisResult) -> None:
        completed = self._run(
            [sys.executable, "-m", "ruff", "check", "--isolated", "--output-format=json", str(root)]
        )
        if completed.returncode not in (0, 1) or not completed.stdout.strip():
            result.warnings.append("Ruff 執行失敗：" + (completed.stderr.strip()[:200] or "沒有 JSON 輸出"))
            return
        try:
            payload = json.loads(completed.stdout or "[]")
        except json.JSONDecodeError:
            result.warnings.append(
                "Ruff 未能執行（請執行 pip install -r requirements.txt）："
                + (completed.stderr.strip()[:200] or "沒有 JSON 輸出")
            )
            return
        for item in payload:
            rule = item.get("code", "RUFF")
            severity = "MEDIUM" if rule.startswith(("F", "E9")) else "LOW"
            result.findings.append(
                StaticFinding(
                    tool="Ruff",
                    rule_id=rule,
                    severity=severity,
                    confidence="HIGH",
                    message=item.get("message", "Ruff 程式碼品質問題"),
                    filename=self._relative_filename(root, item.get("filename", "")),
                    line=item.get("location", {}).get("row"),
                    code=item.get("fix", {}).get("message", "") if item.get("fix") else "",
                )
            )

    def analyze(self, files: list[ChangedFile]) -> StaticAnalysisResult:
        result = StaticAnalysisResult()
        with TemporaryDirectory(prefix="pr-review-agent-") as temporary:
            root = Path(temporary)
            self._prepare_files(root, files, result)
            if not result.scanned_files:
                result.warnings.append("本次 PR 沒有可掃描的 Python 檔案。")
                return result
            try:
                self._run_bandit(root, result)
            except (OSError, subprocess.TimeoutExpired) as exc:
                result.warnings.append(f"Bandit 執行失敗：{exc}")
            try:
                self._run_ruff(root, result)
            except (OSError, subprocess.TimeoutExpired) as exc:
                result.warnings.append(f"Ruff 執行失敗：{exc}")
        return result
