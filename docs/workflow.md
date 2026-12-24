# GitHub Actions 工作流程說明

工作流程檔案是[`.github/workflows/pr-review.yml`](../.github/workflows/pr-review.yml)。

## 觸發條件

```yaml
on:
  pull_request_target:
    types: [opened, synchronize, reopened, ready_for_review]
```

- `opened`：新 PR 立即有第一次審查。
- `synchronize`：push 新 commit 後重新計算，並更新原有留言。
- `reopened`：重新打開 PR 後再檢查。
- `ready_for_review`：草稿轉正式審查時執行；workflow 也以 `if` 跳過仍是 draft 的 PR。

## 為何使用 `pull_request_target`

一般 `pull_request` 對 fork PR 的 token 為唯讀且沒有 Secrets，無法寫入 labels/comment。`pull_request_target` 可在 base repository 的權限下完成回報，但如果 checkout 或執行 PR 程式便可能遭到攻擊。

因此本專案只 checkout `${{ github.event.repository.default_branch }}` 的 Agent 原始碼；PR head 只透過 API 作為文字資料被讀取。不要把 `ref` 改成 `github.event.pull_request.head.sha`，也不要在此 workflow 加入 `pip install .`、`pytest`、`make` 或 PR 提供的 script。

## 權限與 Secrets

```yaml
permissions:
  contents: read
  pull-requests: write
  issues: write
```

工作流程使用 `issues: write` 與 `pull-requests: write` 更新標籤及留言。Gemini API Key 存於 `PR_REVIEW_GEMINI_API_KEY` GitHub Secret；可選 Variable `PR_REVIEW_GEMINI_MODEL` 預設為 `gemini-3.5-flash-lite`，端點固定為 Google 官方相容 API。舊的 OpenAI Secret 不會傳送給 Google。未設 Gemini Secret 時 AI 模組不連線。`pull_request_target` 可能取得 base repository secrets，因此 workflow 明確限制只讓同一 repository 的 PR 使用 AI Key。不要將 Key 寫在 workflow、`.env.example` 或 commit 裡。

## 流程步驟

1. checkout 可信預設分支，並移除 git credentials。
2. 安裝固定範圍的 Python 分析依賴。
3. `python -m src.main` 以 `GITHUB_TOKEN` 呼叫 API。
4. 取得變更 Python 檔的 UTF-8 內容至 OS 暫存目錄，掃描後自動刪除。
5. 建立/同步 Agent labels；有 marker 的舊留言就 PATCH，沒有才 POST。

## 驗證方式與常見問題

- 在 PR 的 **Actions** 頁面確認 job 成功，再確認 Conversation 僅有一則含 `<!-- pr-review-agent -->` 的報告。
- 若 `Resource not accessible by integration`，檢查 repository/organization 的 Actions token 寫入權限與 workflow `issues: write`。
- 若 label 建立失敗，確認 token 對 repository 有 Issues write 權限；既有同名 label 不會被覆寫。
- `AI 狀態 unavailable` 是正常 fallback，通常表示尚未設定 Gemini Secret，或 PR 來自 fork。
- 若 AI endpoint 為本機 Ollama，GitHub-hosted runner 無法連進你的電腦；該設定只適合 self-hosted runner 或本機實驗。
