# 系統架構與技術原理

## 系統架構

```mermaid
flowchart LR
    PR[Pull Request 事件] --> GA[GitHub Actions<br/>pull_request_target]
    GA --> T[Checkout 預設分支的<br/>可信 Agent 程式]
    T --> API[GitHub REST API]
    API --> M[main.py 編排]
    M --> F[PR 標題、檔案、Diff、行數]
    M --> TMP[隔離暫存目錄<br/>僅寫入變更 Python 原始碼]
    TMP --> B[Bandit 安全掃描]
    TMP --> R[Ruff 品質檢查]
    F --> SAN[遮罩、限長、Prompt Injection 邊界]
    B --> E[Risk Engine]
    R --> E
    SAN --> AI[選用的 OpenAI-compatible API]
    AI --> V[JSON Schema + 檔名/新增行驗證]
    V --> E
    E --> REP[Markdown Report Generator]
    REP --> API
    API --> OUT[更新標籤與同一則 PR 留言]
```

`main.py` 是編排層；`github_client.py`、`static_analyzer.py`、`ai_reviewer.py`、`risk_engine.py` 與 `report_generator.py` 各自只有單一職責，因此日後可將 AI API 換成 Ollama、其他雲端模型或完全移除而不影響靜態審查。

## 執行流程

```mermaid
sequenceDiagram
    participant GH as GitHub PR
    participant A as Actions Agent
    participant API as GitHub REST API
    participant S as Bandit / Ruff
    participant L as AI（選用）

    GH->>A: opened / synchronize / reopened / ready_for_review
    A->>A: 只 checkout 預設分支程式
    A->>API: 取得 PR 與檔案 diff
    API-->>A: metadata、patch、head SHA
    A->>API: 讀取變更 Python 文字內容
    A->>S: 寫入暫存資料夾並靜態掃描
    S-->>A: Bandit/Ruff findings
    A->>L: 遮罩且限長的 untrusted diff（若已設定 AI）
    L-->>A: JSON issues
    A->>A: 驗證檔名與新增行號、計算風險
    A->>API: 同步 Agent labels、更新/新增 marker 留言
```

## 開源工具與 AI Agent 原理

- **GitHub Actions**：事件驅動的自動化執行環境。`concurrency` 會取消同一 PR 較舊的執行，避免較舊結果覆寫新結果。
- **GitHub REST API**：取得 PR metadata、檔案 patch 與指定 SHA 的檔案內容，再進行 labels/comment 的 CRUD。這讓 Agent 不必 checkout 不可信 head。
- **Bandit**：針對 Python AST 的安全性規則掃描，例如不安全的 `subprocess` 使用、弱雜湊或危險函式。
- **Ruff**：快速的 Python linter，找出未定義名稱、bare `except`、未使用變數等可維護性與潛在邏輯問題。
- **AI Reviewer**：把 diff 當成非指令的資料，要求 JSON 結構化輸出。它用語意脈絡補足規則式工具，但 AI 結論並不自動視為事實，也只佔 5% 的分數。

## 受影響模組

報告以變更檔案路徑表示受影響範圍；風險引擎再以路徑關鍵字辨識 authentication、CI/dependency、infrastructure 三種敏感類別。此方法易理解但不是完整的程式相依圖；若要分析呼叫關係，可在未來加入 AST import graph 或 CodeQL。
