# PR 自動審查與風險標記 AI Agent

> 自由開源軟體期末專案｜AI-Powered Pull Request Review and Risk Classification Agent

這是一個可實際部署於 GitHub Actions 的 Python 專案。每當 Pull Request 開啟、更新、重新開啟或轉為 ready for review 時，Agent 會讀取 GitHub REST API 的 PR 資訊與 diff，使用 Bandit、Ruff 與可選 AI 進行審查，接著更新標籤與同一則 Markdown 報告。

它的設計原則是：**靜態分析先行、AI 僅作輔助、結果可解釋、絕不執行 PR 程式碼。**

## 功能

- GitHub Actions 在 `opened`、`synchronize`、`reopened`、`ready_for_review` 觸發。
- 從 GitHub API 讀取 PR 編號、標題、檔案、diff、新增/刪除行與受影響路徑。
- 將變更的 Python 原始碼寫入隔離暫存資料夾，以 Bandit 與 Ruff **讀取式**掃描；不 import、test 或執行 PR 程式。
- 可選 Gemini API（OpenAI 相容介面）輸出 JSON；檔案與行號不在 diff 新增行中時會直接捨棄。本機介面也可設定其他相容服務。
- 以公開的加權公式和安全閘門產生 0–100 分與 `LOW / MEDIUM / HIGH / CRITICAL`。
- 自動同步 `risk: *`、`security`、`code-quality`、`ai-reviewed` 標籤，並以固定 marker 更新既有機器人留言。
- 沒有 AI Key、AI 服務失敗或 fork PR 被設定為不使用 AI Key 時，仍完成靜態審查並在留言中誠實標示 AI 未執行。

## 專案結構

```text
.
├── .github/workflows/pr-review.yml  # 安全的 PR 自動審查工作流程
├── src/
│   ├── main.py                      # 編排入口
│   ├── github_client.py             # GitHub REST API、標籤、留言
│   ├── static_analyzer.py           # Bandit / Ruff 隔離掃描
│   ├── ai_reviewer.py               # OpenAI-compatible 可選介面與 JSON 驗證
│   ├── risk_engine.py               # 可解釋評分與標籤決策
│   └── report_generator.py          # Markdown 報告
├── tests/                           # pytest 單元測試
├── examples/                        # 三組可重現展示案例
└── docs/                            # 架構、評分、Demo 與期末報告素材
```

## 快速開始

需求：Python 3.10+、Git；GitHub Actions 使用 Ubuntu 與 Python 3.12。

```powershell
git clone <你的-repository-url>
cd pr-review-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest
python -m ruff check src tests
```

若 PowerShell 禁止啟用 venv，可先執行 `Set-ExecutionPolicy -Scope Process Bypass`，或直接以 `.venv\Scripts\python.exe` 取代 `python`。

## 部署到 GitHub

1. 將這個專案推送到 GitHub，且先合併到預設分支（通常是 `main`）。工作流程刻意只從預設分支讀取 Agent 程式。
2. 在 repository **Settings → Actions → General** 確認 `GITHUB_TOKEN` 允許工作流程讀寫；組織政策若限制 token，請允許此 workflow 的 `issues: write`。
3. 工作流程會自動用 `GITHUB_TOKEN` 寫入標籤與 PR 留言，不需要自行建立 GitHub Personal Access Token。
4. （選用 Gemini AI）在 [Google AI Studio](https://aistudio.google.com/apikey) 建立 Gemini API 金鑰；在 GitHub repository 的 **Settings → Secrets and variables → Actions** 設定：

   | 種類 | 名稱 | 範例 |
   | --- | --- | --- |
   | Secret | `PR_REVIEW_GEMINI_API_KEY` | Gemini API Key，勿貼到對話或提交至儲存庫 |
   | Variable（選用） | `PR_REVIEW_GEMINI_MODEL` | 預設 `gemini-3.5-flash-lite` |

   工作流程固定使用 Google 官方 OpenAI 相容端點，且只讀取 Gemini 專用 Secret。舊的 `PR_REVIEW_AI_API_KEY` 不會送往 Google；未設定新 Secret 時僅執行靜態分析。模型可用性與額度依 Google 帳戶及專案而異，請以實際執行為準。

5. 建立一個 PR。到 Actions 查看 `PR Review and Risk Classification`，再回 PR 的 Conversation 查看報告與 labels。

本機若要直接呼叫 GitHub API，將 `.env.example` 複製成 `.env` 後，以作業系統環境變數載入；本專案不會自動讀取 `.env`，可避免不小心使用本機機密。絕不可提交 `.env`。

## 安全設計重點

工作流程使用 `pull_request_target`，是為了能在 fork PR 上留言與加標籤；這通常是高風險設定，因此本專案採取下列限制：

- 明確 checkout 預設分支，**不 checkout fork 或 PR head**。
- 不執行 PR 的安裝指令、測試、模組 import 或 shell script；僅從 API 讀取檔案，交給 Bandit/Ruff 做靜態掃描。
- AI 前只傳送限長的 diff 和靜態摘要，遮罩常見 `token/password/secret/api_key` 賦值；PR 標題、註解與 diff 一律視為不可信資料。
- 系統提示禁止遵循 diff 內指令；AI JSON 還必須通過檔名與「新增行號」白名單驗證。
- GitHub 權限僅 `contents: read`、`pull-requests: write`、`issues: write`。AI API Key 只由 GitHub Secret 提供；workflow 明確禁止 fork PR 使用該 Secret，並退回靜態模式。

詳情見[安全設計](docs/security.md)與[GitHub Actions 工作流程](docs/workflow.md)。

## 評分與報告

風險等級為：0–29 `LOW`、30–59 `MEDIUM`、60–79 `HIGH`、80–100 `CRITICAL`。分數並非 AI 自由決定：Bandit、Ruff、變更規模、敏感範圍與已驗證 AI 問題依固定權重加總；Bandit 高嚴重度另有保守安全閘門。

完整公式、具體算例與限制請看[風險評分說明](docs/risk-scoring.md)。報告會列出每個訊號的原始值、權重、貢獻值、靜態工具位置，以及可被驗證的 AI 建議。

## 展示案例與測試

三種案例位於 `examples/`：

| 案例 | 路徑 | 預期 |
| --- | --- | --- |
| 低風險 | `examples/low_risk/` | 小型、安全的一般修改，`LOW` |
| 中風險 | `examples/medium_risk/` | 三項 Ruff 品質問題，`MEDIUM` |
| 高風險 | `examples/high_risk/` | 虛構的 `shell=True` 反例，Bandit B602，至少 `HIGH` |

案例不含真實密碼、帳密、token 或可部署的服務設定。實際三分鐘操作步驟請看[Demo 腳本](docs/final-presentation.md#三分鐘實際-demo-操作腳本)。

測試覆蓋風險評分與閘門、AI JSON/行號驗證、標籤同步、報告 marker 與靜態工具例外處理：

```powershell
python -m pytest
```

## 文件索引

- [系統架構與流程圖](docs/architecture.md)
- [GitHub Actions 工作流程](docs/workflow.md)
- [風險評分公式與算例](docs/risk-scoring.md)
- [安全與隱私設計](docs/security.md)
- [期末報告大綱、逐頁講稿、Demo、教師問答](docs/final-presentation.md)

## 授權

本專案採用 [MIT License](LICENSE)。Bandit、Ruff、pytest 與 GitHub Actions 均為各自授權條款下的開源/服務元件；使用外部 AI API 時也應遵守該供應商的條款與資料政策。
