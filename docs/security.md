# 安全與隱私設計

## 威脅模型

PR 的程式碼、檔名、註解、標題、diff 和 fork 作者都視為不可信。主要風險包括：惡意程式在有寫入 token 的 runner 執行、Prompt Injection 誘導 AI、將 token/密碼傳給第三方、AI 捏造問題，以及 fork PR 無法取得 Secrets。

| 風險 | 實作中的防護 | 剩餘限制 |
| --- | --- | --- |
| 不可信 PR 程式執行 | `pull_request_target` 只 checkout 預設分支；不 `pip install .`、不 test、不 import PR；掃描只在暫存目錄以 Bandit/Ruff 讀取。 | 靜態分析工具本身仍是依賴，需使用受信任版本與 GitHub runner。 |
| Prompt Injection | system 指令明確把 diff 當資料、`UNTRUSTED_PR_DATA` 分隔、JSON only、temperature 0。 | 語言模型不能保證 100% 抗注入，所以輸出仍需驗證與人工覆核。 |
| AI 幻覺位置 | 僅接受本次 patch 新增行的檔名與行號；其餘 issue 捨棄。 | 位置正確不代表語意判斷一定正確。 |
| 機密外洩 | Key 僅 GitHub Secrets；傳送 AI 前遮罩常見 assignment/token pattern，並限制 diff 長度。 | Regex 不是完整 DLP；含敏感個資或專有碼的 repository 應先取得資料外傳核准或關閉 AI。 |
| Fork PR / Secret | `pull_request_target` 可能取得 base repository secrets，workflow 因此明確禁止 fork PR 使用 AI Key；`AIReviewer` 回傳 `unavailable`，仍跑本地 Bandit/Ruff。 | fork 的 API 權限由 repository/organization policy 決定，需實際測試。 |
| 權限過大 | 工作流程只有 `contents: read`、`pull-requests: write`、`issues: write`。 | GitHub 組織可再以 ruleset 限制 workflow 與 Actions。 |

## 不應做的修改

- 不要在本 workflow checkout `github.event.pull_request.head.sha`。
- 不要在 `pull_request_target` 加入 PR 提供的 script、`make`、`tox`、`pytest`、容器 build 或依賴安裝。
- 不要將 `GITHUB_TOKEN`、AI Key 或 `.env` 寫進 repository、issue、PR comment 或 log。
- 不要把 AI 的建議直接當成自動合併、刪除檔案或安全結論。

## 維運建議

定期更新 `requirements.txt` 的開源工具版本、開啟 Dependabot、限制誰可修改 workflow、檢查 Actions log 是否意外含敏感資料。若 AI 廠商不允許傳送原始碼，維持未設定 `AI_API_KEY` 即可得到完全本地（GitHub runner 內）靜態分析模式。
