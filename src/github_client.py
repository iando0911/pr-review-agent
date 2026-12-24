"""最小化且可替換的 GitHub REST API 用戶端。"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

from .models import ChangedFile


class GitHubAPIError(RuntimeError):
    """GitHub API 呼叫失敗，保留 HTTP 狀態供呼叫端判斷。"""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True, slots=True)
class LabelDefinition:
    name: str
    color: str
    description: str


LABEL_DEFINITIONS: dict[str, LabelDefinition] = {
    "risk: low": LabelDefinition("risk: low", "0E8A16", "PR Agent：低風險"),
    "risk: medium": LabelDefinition("risk: medium", "FBCA04", "PR Agent：中風險"),
    "risk: high": LabelDefinition("risk: high", "D93F0B", "PR Agent：高風險"),
    "risk: critical": LabelDefinition("risk: critical", "B60205", "PR Agent：嚴重風險"),
    "security": LabelDefinition("security", "B60205", "PR Agent：發現安全性議題"),
    "code-quality": LabelDefinition("code-quality", "5319E7", "PR Agent：發現程式碼品質議題"),
    "ai-reviewed": LabelDefinition("ai-reviewed", "1D76DB", "PR Agent：AI 輔助審查已完成"),
}

MANAGED_LABELS = frozenset(LABEL_DEFINITIONS)


class GitHubClient:
    """只使用 GitHub REST API，不需執行 PR checkout 的任何程式。"""

    def __init__(
        self,
        token: str,
        repository: str,
        api_url: str = "https://api.github.com",
    ) -> None:
        if not token:
            raise ValueError("缺少 GITHUB_TOKEN")
        if "/" not in repository:
            raise ValueError("GITHUB_REPOSITORY 必須是 owner/repository")
        self.token = token
        self.repository = repository
        self.api_url = api_url.rstrip("/")

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | list[Any] | None = None,
    ) -> Any:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = Request(
            f"{self.api_url}{path}",
            data=data,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "pr-review-agent",
                "Content-Type": "application/json",
            },
        )
        try:
            with urlopen(request, timeout=30) as response:  # nosec B310: fixed GitHub API URL
                raw = response.read().decode("utf-8")
        except HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")[:500]
            raise GitHubAPIError(
                f"GitHub API {method} {path} 失敗：HTTP {exc.code} {details}", exc.code
            ) from exc
        except URLError as exc:
            raise GitHubAPIError(f"無法連線至 GitHub API：{exc.reason}") from exc
        return json.loads(raw) if raw else None

    @property
    def _repo_path(self) -> str:
        return f"/repos/{self.repository}"

    def get_pull_request(self, number: int) -> dict[str, Any]:
        return self._request("GET", f"{self._repo_path}/pulls/{number}")

    def get_pull_request_files(self, number: int) -> list[ChangedFile]:
        files: list[ChangedFile] = []
        page = 1
        while True:
            rows = self._request(
                "GET", f"{self._repo_path}/pulls/{number}/files?per_page=100&page={page}"
            )
            if not rows:
                break
            for item in rows:
                files.append(
                    ChangedFile(
                        filename=item["filename"],
                        status=item.get("status", "modified"),
                        additions=int(item.get("additions", 0)),
                        deletions=int(item.get("deletions", 0)),
                        patch=item.get("patch", "") or "",
                    )
                )
            if len(rows) < 100:
                break
            page += 1
        return files

    def get_file_content(self, filename: str, ref: str) -> str:
        """讀取指定 SHA 的檔案內容；只供靜態工具讀取，從不 import 或執行。"""

        safe_name = quote(filename, safe="/")
        data = self._request("GET", f"{self._repo_path}/contents/{safe_name}?ref={quote(ref)}")
        if data.get("encoding") != "base64":
            raise GitHubAPIError(f"不支援 {filename} 的內容編碼")
        try:
            return base64.b64decode(data["content"]).decode("utf-8")
        except (KeyError, UnicodeDecodeError, ValueError) as exc:
            raise GitHubAPIError(f"{filename} 不是可分析的 UTF-8 文字檔") from exc

    def _label_exists(self, name: str) -> bool:
        try:
            self._request("GET", f"{self._repo_path}/labels/{quote(name, safe='')}")
            return True
        except GitHubAPIError as exc:
            if exc.status == 404:
                return False
            raise

    def ensure_label(self, name: str) -> None:
        """必要時建立 Agent 管理的標籤，不覆蓋使用者自行調整的既有顏色。"""

        if name not in LABEL_DEFINITIONS or self._label_exists(name):
            return
        definition = LABEL_DEFINITIONS[name]
        try:
            self._request(
                "POST",
                f"{self._repo_path}/labels",
                {
                    "name": definition.name,
                    "color": definition.color,
                    "description": definition.description,
                },
            )
        except GitHubAPIError as exc:
            # 另一個 PR workflow 可能剛好同時建立同名 label；此時可安全繼續。
            if exc.status != 422:
                raise

    def sync_labels(self, number: int, desired: set[str]) -> None:
        """移除舊 Agent 標籤後加上本次結果，確保只有一種 risk 等級。"""

        for name in desired:
            self.ensure_label(name)
        current = self._request("GET", f"{self._repo_path}/issues/{number}/labels")
        for label in current:
            name = label["name"]
            if name in MANAGED_LABELS:
                self._request(
                    "DELETE",
                    f"{self._repo_path}/issues/{number}/labels/{quote(name, safe='')}",
                )
        if desired:
            self._request("POST", f"{self._repo_path}/issues/{number}/labels", {"labels": sorted(desired)})

    def upsert_review_comment(self, number: int, body: str) -> str:
        """以固定 HTML marker 找出舊留言並更新，避免每次同步都新增一則。"""

        marker = "<!-- pr-review-agent -->"
        page = 1
        comments: list[dict[str, Any]] = []
        while True:
            rows = self._request(
                "GET", f"{self._repo_path}/issues/{number}/comments?per_page=100&page={page}"
            )
            comments.extend(rows)
            if len(rows) < 100:
                break
            page += 1
        existing = next(
            (
                item
                for item in reversed(comments)
                if marker in item.get("body", "")
                and item.get("user", {}).get("login") == "github-actions[bot]"
            ),
            None,
        )
        if existing:
            self._request("PATCH", f"{self._repo_path}/issues/comments/{existing['id']}", {"body": body})
            return "updated"
        self._request("POST", f"{self._repo_path}/issues/{number}/comments", {"body": body})
        return "created"
