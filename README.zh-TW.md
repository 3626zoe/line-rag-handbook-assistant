# LINE RAG 手冊問答助理

[English](README.md) · **繁體中文**

在 LINE 用繁體中文查詢英文版《Canadian Biosafety Handbook》。Bot 搜尋手冊、整理中文回答，並附上檢索段落的 PDF 頁碼，讓讀者可以開啟原文核對。

**我的工作。** 我從課程 Lab 延伸實作，將回答模型從 Anthropic 切換為 OpenAI、處理 Windows 中文路徑的 FAISS 載入問題，再從命令列一路驗證到 LINE 手機端。

## 實際展示

測試問題為「生物安全櫃多久要認證一次？」。原版 CLI 輸出了繁中回答與 p.142、p.157、p.158、p.293；手機測試確認 LINE 對話也收到回答與頁碼。頁碼是檢索段落的 PDF 檢視器頁碼，讓讀者據以查閱原文。

## 系統架構

![從手冊索引、問題檢索到 LINE 回覆的資料流](docs/architecture.svg)

1. **建庫** — ingest.py 逐頁讀 PDF，每段最多 1,000 字元，目標重疊 150 字元。Voyage 每批處理最多 32 段，FAISS 索引、段落和頁碼存於本機。
2. **問答** — rag.py 用同一個 Voyage 模型將問題向量化，以 FAISS 取最多四段原文，再交給 OpenAI 生成繁中回答。程式將來源頁碼轉成從 1 起算、去重並排序。回答包含設定的「找不到相關內容」措辭時省略頁碼。
3. **收發** — LINE 透過 ngrok 將事件送到本機 FastAPI。app.py 驗證簽章，透過 LINE Reply API 回傳文字；ask.py 可直接呼叫同一套問答流程。

## 整合與排錯

| 問題 | 處理 | 驗證結果 |
| --- | --- | --- |
| Anthropic 在生成階段回傳 401 | 沿用 LangChain 的模型初始化，改設定為 OpenAI、安裝對應套件並設定金鑰，保留 Voyage 檢索。 | CLI 成功輸出中文回答與頁碼。 |
| Windows 上 FAISS 讀取含中文的完整路徑失敗 | 原版改從專案資料夾用相對路徑載入；公開版由 Python 開檔後把位元組交給 FAISS。 | 原版在 Windows 通過讀取；公開版另以含中文的資料夾完成離線讀寫。 |
| CLI 成功後仍需確認 LINE 能送達 | 啟動 Uvicorn 與 ngrok、設定 LINE webhook 和憑證，再用手機傳送文字。 | 在手機對話中實際收到回答與頁碼。 |

## 本機執行

在 repo 根目錄開 PowerShell，使用 Python 3.11。從[加拿大公共衛生署](https://www.canada.ca/content/dam/phac-aspc/migration/cbsg-nldcb/cbh-gcb/assets/pdf/cbh-gcb-eng.pdf)取得英文 PDF。

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
New-Item -ItemType Directory -Force rawdata
~~~

將手冊放在 `rawdata/cbh-gcb-eng.pdf`。本機 .env 填入 Voyage 和 OpenAI 金鑰，確認 config.yaml 的模型可由你的 OpenAI API 專案存取，再執行：

~~~powershell
.\.venv\Scripts\python.exe ingest.py
.\.venv\Scripts\python.exe ask.py "生物安全櫃多久要認證一次？"
~~~

新版從 PDF 重建索引，將 FAISS 向量和 JSON 文件資料存入 `index/handbook.zip`。僅載入自己在本機建立的索引。要測手機收發，再填入 LINE channel secret 與 access token，在終端機 A 啟動 Uvicorn，在終端機 B 啟動已驗證帳號的 ngrok：

~~~powershell
# Terminal A
.\.venv\Scripts\python.exe -m uvicorn app:app --port 8000
~~~

~~~powershell
# Terminal B
ngrok http 8000
~~~

將當前 ngrok HTTPS 網址加上 `/callback` 設為 LINE webhook，完成 Verify 並開啟 Use webhook，最後從手機傳送問題。

## 驗證範圍

原版已確認 CLI 與 LINE 實際收發。公開版已在 Python 3.11 安裝依賴，使用三頁測試 PDF 與真實 FAISS 驗證建庫、中文路徑、檢索、頁碼、CLI、webhook 簽章與錯誤回覆。離線測試以替身模擬遠端模型與 LINE 送信。公開版仍需在本機以有效憑證重測手機流程。
