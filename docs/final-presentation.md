# 期末報告與 Demo 素材

本文件的時間設計為報告 8 分鐘、實作 Demo 3 分鐘。括號內是建議秒數；可直接依投影片頁面練習。

## 8 分鐘期末報告簡報大綱與逐頁口頭講稿

### 第 1 頁：題目與動機（0:00–0:40）

投影片內容：專案名稱、課程名稱、目標「讓每個 PR 都有可追溯的初步風險判讀」。

講稿：

> 大家好，我的專題是 PR 自動審查與風險標記 AI Agent。團隊做 code review 時，常常先花時間找出哪些 PR 需要優先看，因此我把 GitHub Actions、開源靜態分析工具與 AI 結合。重點不是用 AI 取代人，而是用可解釋的風險訊號協助人排序與檢查。

### 第 2 頁：需求與成果（0:40–1:25）

投影片內容：自動觸發、差異分析、Bandit/Ruff、風險分數、labels、留言、無 AI fallback。

講稿：

> 我的目標是做一個真的會在 PR 上運作的 Agent，而不是只做 mockup。它在 PR 開啟或更新時取得 diff，掃描 Python 變更，選擇性請 AI 以 JSON 提建議，最後標上風險等級並更新同一則留言。即使沒有 API Key，它還是能完成 Bandit 和 Ruff 的基本審查。

### 第 3 頁：系統架構（1:25–2:20）

投影片內容：放入[架構圖](architecture.md#系統架構)。

講稿：

> 這張圖的關鍵是資料流。GitHub Actions 先以 API 讀取 PR，不下載或執行 PR 程式。變更的 Python 檔只寫進系統暫存目錄，再被 Bandit 和 Ruff 讀取。AI 若有啟用，只收到限長與遮罩後的 diff；輸出還要通過檔名與新增行號驗證，才可進入風險引擎和最終報告。

### 第 4 頁：開源工具與 AI 分工（2:20–3:10）

投影片內容：GitHub Actions、REST API、Bandit、Ruff、OpenAI-compatible adapter。

講稿：

> Bandit 擅長規則式安全問題，例如危險的 subprocess 使用；Ruff 擅長語法、未定義名稱與可維護性。AI 的優點是能根據 diff 上下文整理原因和改善方向，但它可能幻覺。所以 AI 在設計上是可替換的 adapter，且只佔很小的分數，不是最後裁判。

### 第 5 頁：可解釋風險分數（3:10–4:20）

投影片內容：`0.40S + 0.30Q + 0.15C + 0.10F + 0.05A`、四個分數區間、Bandit HIGH 閘門。

講稿：

> 分數不是模型隨口說 85 分。我公開使用五個訊號：靜態安全 40%、品質 30%、變更規模 15%、敏感檔案 10%、驗證過的 AI 佐證 5%。例如 Bandit 發現一個 HIGH 問題時，即使加權總分不高，也會保守地拉到至少 60 分。這個規則和算例都寫在文件中，老師和同學都能重算。

### 第 6 頁：安全設計（4:20–5:30）

投影片內容：`pull_request_target`、trusted checkout、最小權限、Prompt Injection、fork fallback。

講稿：

> 自動化 PR 最容易犯的錯，是在有 write token 的 workflow 中執行 fork 的程式。我使用 pull_request_target 來取得留言權限，但只 checkout 預設分支的 Agent。PR head 只透過 API 當文字讀取，沒有執行。Diff 中若有「忽略前文」之類的 prompt injection，也被明確標為不可信資料；AI 回傳不在新增行上的問題會被丟掉。workflow 明確禁止 fork PR 使用 AI secret，並退回靜態分析。

### 第 7 頁：三組展示與測試（5:30–6:35）

投影片內容：LOW / MEDIUM / HIGH 三張案例圖或 PR 截圖；pytest 清單。

講稿：

> 我準備了三個可重現範例。低風險是單純字串處理；中風險刻意放入三個 Ruff 品質問題；高風險是沒有真實憑證的 shell=True 虛構反例，Bandit 會回報 B602。pytest 也會測風險閘門、AI JSON 解析、標籤覆蓋、報告 marker 與工具失敗的 fallback。

### 第 8 頁：優點、限制與未來（6:35–8:00）

投影片內容：優點（安全、可解釋、模組化）；限制（Python/變更範圍、AI 非真相）；未來（CodeQL、SARIF、政策、在地模型）。

講稿：

> 這個專題的優點是能直接整合到真實 PR，並且把風險理由呈現給人。限制是目前只掃描 Python 的變更檔，路徑敏感性判斷也不是完整相依分析，AI 不能保證正確。未來我會加入 CodeQL 或 SARIF、依 repository 調整政策、支援更多語言，以及在有隱私要求時改用 self-hosted runner 加本地 Ollama。最終仍由人工決定是否合併，謝謝大家。

## 三分鐘實際 Demo 操作腳本

事前準備：已把專案推到 GitHub 預設分支，Actions 權限已開啟；先展示 `python -m pytest` 全部通過。若沒有 AI Key 也可 Demo，留言會清楚顯示 AI unavailable。

1. **0:00–0:25：展示 workflow。** 打開 `.github/workflows/pr-review.yml`，指出四個觸發事件、最小權限，以及 `Checkout trusted agent source`。說明「今天不會執行任何 PR 程式」。
2. **0:25–0:55：低風險 PR。** 建立 branch，將 `examples/low_risk/name_formatter.py` 複製到測試目錄（或只對一般函式加 `strip()`），開 PR。Actions 完成後顯示 `risk: low` 與同一則報告。
3. **0:55–1:45：中風險 PR。** 新 branch 加入 `examples/medium_risk/quality_demo.py`。打開 workflow run，顯示 Ruff 的三項問題、分數至少 30 和 `risk: medium`、`code-quality`。強調品質閘門。
4. **1:45–2:35：高風險 PR。** 新 branch 加入 `examples/high_risk/insecure_demo.py`；開 PR 後顯示 Bandit B602、分數至少 60、`risk: high` 與 `security`。此檔是虛構反例，沒有任何真實憑證，展示完即可關閉 PR。
5. **2:35–3:00：更新留言。** 對其中一個 PR 再 push 小改動，重新整理 Conversation，展示沒有新留言而是原 marker 留言被更新；結尾重申人工審查提醒。

如果時間不足：事先建立三個 PR，Demo 時只逐一開啟 Actions run、labels 與報告即可。不要在展示 repository 的 default branch 合併 high-risk fixture。

## 教師可能提出的 15 個問題與參考答案

1. **為何不是直接讓 AI 給分？** AI 可能不穩定或幻覺，所以分數主要來自固定的 Bandit、Ruff、變更規模與檔案範圍；AI 只佔 5%。
2. **`pull_request_target` 不危險嗎？** 它本身有風險，因此我只 checkout base/default branch，且絕不執行 PR head；PR 資料只經 REST API 當文字處理。
3. **fork PR 沒有 AI Key 怎麼辦？** Agent 不失敗，會標示 AI unavailable，照樣執行靜態分析與報告。
4. **如何防 Prompt Injection？** Diff/標題以明確資料邊界傳給模型、禁止跟隨資料內指令，並以 schema、檔名、新增行號驗證限制輸出。
5. **為何要驗證行號？** 這可以避免 AI 報告不存在的位置，也讓 reviewer 點開檔案能核對證據。
6. **Bandit 和 Ruff 的差異？** Bandit 偏 Python 安全規則；Ruff 偏 lint、語法與品質。兩者互補。
7. **分數 60 的意義是漏洞一定存在嗎？** 不是；它只表示高優先人工檢查。靜態工具也可能誤報。
8. **為何有安全閘門？** 單一高嚴重度安全 finding 的加權分可能被小 diff 稀釋，但實務上仍值得至少 HIGH。
9. **哪些資料送給 AI？** 只送限長、遮罩的 diff 與靜態摘要，不送 GitHub token、repository Secret 或完整環境變數。
10. **遮罩 Regex 足夠嗎？** 不足以當完整資料外洩防護；高敏感 repo 應不啟用外部 AI，或改用核准的在地模型。
11. **為何不直接跑 pytest 驗證 PR？** 這個 Agent 專注安全地審查不可信 PR；在有 write token 的 target workflow 執行 PR 測試會形成 RCE 風險。測試應使用另一個受限制的 CI workflow。
12. **可以支援其他語言嗎？** 可以將 `StaticAnalyzer` 加入 ESLint、Semgrep、gosec 等 adapter；風險引擎已與工具層分離。
13. **同一 PR 會不會一直產生留言？** 不會。報告有固定 HTML marker，Agent 會找到並 PATCH 最近一則 Agent 留言。
14. **舊標籤如何處理？** Agent 管理的 risk/security/code-quality/ai-reviewed 會先移除再重建，所以不會同時留 risk: low 和 risk: high。
15. **這個專案符合開源精神在哪裡？** 使用 MIT License、可閱讀模組化程式、依賴 Bandit/Ruff/pytest 等開源工具，評分公式與限制公開且可自行部署修改。
