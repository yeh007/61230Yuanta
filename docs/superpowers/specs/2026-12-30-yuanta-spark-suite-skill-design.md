# 元大 SPARK API 測試沙盒與可攜式唯讀 Skill（`yuanta-spark-suite`）設計文件

## 1. 目標與動機（Intent & Why）
在 `D:\Project\61230Yuanta\` 建立一套**完全自包含、可跨電腦移轉、嚴格唯讀**的元大證券 SPARK API（`YuantaSparkAPI.dll`, .NET 8 / `pythonnet`）測試沙盒與 Antigravity Skill（`.agents/skills/yuanta-spark-suite/`），比照既有的富邦 `fubon-neo-suite` 架構與安全規範，提供 6 大唯讀查詢模組：

1. **01 / 即時報價與標的資訊（`query_quote.py`）**：
   - `GetWatchListAll`（報價表快照，支援上市 `TWSE`、上櫃 `TWOTC`、興櫃 `TWEMERGING`、期貨 `TAIFEX`）
   - `GetStockInformation`（標的資訊查詢）
   - `GetStkTickDetail`（當日分時明細）
   - `GetStkClassifyPrice`（分價量表）
2. **02 / 歷史 K 線（`query_kline.py`）**：
   - `GetKLine`（1/5/15/30/60 分 K、日/週/月 K，上市櫃股票；內建官方查詢區間防呆）
3. **03 / 現貨帳務與資金（`query_accounting.py`）**：
   - `GetStoreSummary`（股票庫存綜合總表）
   - `GetUnrealizedGainLossDetail`（未實現損益明細）
   - `GetHisRealizedGainLoss`（已實現損益）
   - `GetBankBalance`（銀行餘額）
   - `GetStkTransactionOutlay`（近三日台幣交割款）
   - `GetPrefundedMargin` / `GetStockEarmark`（預繳款項與股票圈存唯讀查詢）
4. **04 / 當日委成回報（`query_reports.py`）**：
   - `GetRealReport`（即時回報查詢）
   - `GetRealReportMerge`（即時回報彙總查詢）
   - `GetOrderTradeReport`（委託成交綜合回報）
5. **05 / 條件單策略紀錄（唯讀，`query_conditions.py`）**：
   - `GetConditionStrategy`（現行有效條件單策略：停損利/移動鎖利/二擇一/母子單/多條件/全部）
   - `GetHisConditionStrategy`（歷史條件單策略紀錄）
   - 輸出尾端固定附加「僅唯讀查詢，禁止建立／刪除條件單」安全提示。
6. **06 / 期貨查價探測與期貨唯讀帳務（`query_futures.py`）**：
   - 以現有證券帳號實測 `GetWatchListAll` 搭配 `enumMarketType.TAIFEX` 查詢期貨即時報價（例如台指期近月 `TXF...`），回報「未開通期貨的證券帳號是否具備期貨查價權限」與伺服器實際回傳狀態碼（如 `dwIndex=5` 權限不足或正常報價）。
   - 亦支援唯讀查詢 `GetFutStoreSummary`、`GetOVFutStoreSummary`、`GetFutInterestStore`、`GetFutSprStore`（若有期貨帳號或測試權限行為時使用，無權限時優雅回報不崩潰）。

## 2. 範圍、非目標與安全紅線（Goals / Non-Goals / Anti-Goals）
- **Goals**：
  - **零外部專案依賴（可攜性）**：整個 `.agents/skills/yuanta-spark-suite/` 資料夾複製到任意新電腦的 `<專案>/.agents/skills/` 或 `~/.gemini/config/skills/` 後，執行 `setup.ps1` / `setup.sh`、填寫 `.env`（含官方 SDK DLL 目錄 `YUANTA_SDK_DIR`）即可獨立運作。
  - **一致的 CLI 與輸出**：6 支腳本均為單次短連線查詢（`Open → Login → Request/Wait → Logout → Close/Dispose`），預設輸出 Markdown 表格，皆支援 `--json` 結構化輸出與 `--env-file <path>`。
  - **跨平台登入與憑證相容**：預設環境 `YUANTA_ENV=PROD`，支援 Windows 系統憑證存放區登入（2 參數 `Login(Account, Pass)`）與 macOS/Linux `.pfx` 檔案登入（4 參數 `Login(PfxPath, PfxPass, Account, Pass)`）。
  - **完整文件與離線測試**：精簡 `SKILL.md`、`README.md`、6 份 `references/01~06.md`、以及完整離線單元測試 `tests/test_yuanta_spark_suite_skill.py`。
- **Non-Goals**：
  - 不在 Skill 中實作任何真實下單、改價、改量、刪單、興櫃下單、期貨組合/拆解、條件單建立/刪除、預繳款項申請或股票圈存申請。
  - 不做長駐 WebSocket/訂閱行情 Daemon 或資料庫寫入。
  - 不將 67MB 的官方 `YuantaSparkAPI_win-x64_Python/` 二進位 DLL 複製進 Skill 或提交至 Git。
- **Anti-Goals（絕對不可發生）**：
  - **嚴禁呼叫任何寫入／送單 API**：`SendStockOrder`、`SendEmgStockOrder`、`SendFutureOrder`、`SendFutureCombined`、`SendFutureApart`、`SendAlgoCOOdrStrategy`、`DeleteAlgoCOOdrStrategy`、`SendPrefundedMargin`、`SendStockEarmark`。
  - **嚴禁外洩敏感資訊**：不可將 `.env`、`.pfx`、`log/`、`.venv/` 提交至版控；不可在任何標準輸出、錯誤訊息或日誌中印出登入密碼或憑證密碼。
  - **不可觸發官方頻率鎖帳**：官方限制連續重複登入與每秒查詢次數（超限觸發 `dwIndex=13` 使用限制、`dwIndex=14` 停權）；單次多筆查詢之間須有安全節流間隔（預設 `0.5s`～`1.0s`），且遇到 `dwIndex=13/14` 立即中止不重試。

## 3. 環境約束（Constraints）
1. **專案根目錄**：`D:\Project\61230Yuanta\`（獨立於 `d:\Project\61228Fuban\`）。
2. **正式環境實測**：使用者目前以 `PROD` 正式環境與**證券帳號（`S` + 4碼分公司 + 7碼帳號，共 12 碼）**為主，未開通期貨帳號；實測時必須嚴格遵守唯讀規則。
3. **執行時期依賴**：
   - Python 3.8+（本機為 Python 3.13.6）＋ `pythonnet`、`python-dotenv`。
   - `.NET 8.0` Runtime/SDK：目前本機尚未安裝系統 `dotnet`；官方解壓包 `YuantaSparkAPI_win-x64_Python/` 內含 `coreclr.dll` / `hostfxr.dll`。`_client.py` 載入策略先嘗試 `pythonnet.load("coreclr")`（若系統無全域 .NET 8，則嘗試指定 `clr_loader.get_coreclr(runtime_config=...)` 或官方目錄內建 runtime）；若兩者皆失敗，提供清楚的 `.NET 8 SDK` 安裝指引與 `DOTNET_ROOT` 排查提示。
4. **Windows `.env` 憑證與密碼格式**：
   - Windows 登入：`YUANTA_ACCOUNT`、`YUANTA_PASSWORD` 必填；若憑證已匯入 Windows 個人憑證存放區，`YUANTA_CERT_PATH` 與 `YUANTA_CERT_PASSWORD` 可留空。
   - 若使用者同時填寫 `YUANTA_CERT_PATH` 與 `YUANTA_CERT_PASSWORD`（或於 macOS/Linux 執行），`_client.py` 透過 `YUANTA_LOGIN_MODE=auto|store|pfx`（預設 `auto`：Windows 優先 `store`、若設定 `pfx` 或非 Windows 則走 4 參數 `Login(pfx_path, pfx_pass, account, password)`）自動切換。

## 4. 方案比較與選擇（Approaches）
- **方案 A：單一自包含可攜式 Skill `yuanta-spark-suite/` ＋ 同步事件包裝 `_client.py`（使用者已選用）**
  - 全部腳本、設定範本、安裝腳本與 6 份 `references/*.md` 集中在單一資料夾內；67MB 官方 DLL 維持在外部 `YUANTA_SDK_DIR`。
  - 每次 CLI 呼叫以單次連線＋`threading.Event` 同步等待 `OnResponse` 回應後即登出釋放。
  - **優點**：與 `fubon-neo-suite` 架構與操作習慣 100% 一致、無背景進程負擔、易於移轉與離線測試。
  - **取捨**：每次 CLI 呼叫需重新連線登入（約 2～4 秒），不適合高頻毫秒級輪詢。
- **方案 B：常駐本機 Daemon / HTTP Proxy ＋ 輕量 CLI（未採用）**
  - 雖可省去重登時間，但增加進程生命週期管理、跨電腦移轉複雜度高，且不符合 Windows sandbox 下單次呼叫即用即走的 Skill 原則。

## 5. 專案與可攜式 Skill 資料夾結構
```text
D:\Project\61230Yuanta\
├── .gitignore                                      # 忽略 .env, .venv/, *.pfx, log/, __pycache__/, YuantaSparkAPI_win-x64_Python/
├── .env.example                                    # 沙盒根目錄環境變數範本（與 Skill 內一致）
├── .agents/
│   ├── rules/
│   │   └── no-real-orders.md                       # 強制全域規則（always_on）：嚴禁任何元大下單/刪改/條件單執行/圈存預繳
│   └── skills/
│       └── yuanta-spark-suite/
│           ├── SKILL.md                            # Agent 入口：觸發條件、快速指令對照表、安全規則與參考文件索引
│           ├── README.md                           # 新電腦移轉與安裝完整手冊（.NET 8 / Python / pythonnet / SDK 目錄 / .env）
│           ├── .env.example                        # 可攜式環境變數範本
│           ├── .gitignore                          # 保護整包移轉後產生的 .env, .venv/, *.pfx, log/, __pycache__/
│           ├── requirements.txt                    # pythonnet>=3.0.3, python-dotenv>=1.0.0
│           ├── setup.ps1                           # Windows 一鍵建立 .venv、安裝套件、檢查 .NET 8 與 SDK 目錄、建立 .env
│           ├── setup.sh                            # macOS / Linux 一鍵建立 .venv、安裝套件、檢查 .NET 8 與 SDK 目錄、建立 .env
│           ├── scripts/
│           │   ├── _client.py                      # 自包含設定載入、.NET/DLL 載入、OnResponse 同步事件等待器、登入與安全防護
│           │   ├── query_quote.py                  # 01 即時報價 / 標的資訊 / 分時明細 / 分價量表
│           │   ├── query_kline.py                  # 02 歷史 K 線查詢
│           │   ├── query_accounting.py             # 03 現貨帳務（庫存/未實現/已實現/銀行餘額/交割款/預繳/圈存）
│           │   ├── query_reports.py                # 04 當日即時回報與委託成交綜合回報
│           │   ├── query_conditions.py             # 05 現行與歷史條件單唯讀查詢
│           │   └── query_futures.py                # 06 期貨報價探測（TAIFEX）與期貨帳務唯讀查詢
│           └── references/
│               ├── 01-quote.md
│               ├── 02-kline.md
│               ├── 03-accounting.md
│               ├── 04-reports.md
│               ├── 05-conditions.md
│               └── 06-futures.md
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-12-30-yuanta-spark-suite-skill-design.md
└── tests/
    └── test_yuanta_spark_suite_skill.py            # 完整離線單元測試（Mock YuantaSparkAPITrader + OnResponse 事件流）
```

## 6. 關鍵設計細節

### 6.1 `.env` 設定欄位與尋找順序
`_client.py` 支援 `--env-file` 明確指定；未指定時依序尋找：
1. Skill 資料夾內 `.env`（`.agents/skills/yuanta-spark-suite/.env`）
2. 當前工作目錄（CWD）`.env`（如 `D:\Project\61230Yuanta\.env`）

環境變數規格：
```env
# 環境模式：PROD（正式環境）或 UAT（測試環境）
YUANTA_ENV=PROD

# 登入帳號：證券為 S + 4碼分公司 + 7碼帳號（例如 S98875005091）；期貨為 F + 17碼
YUANTA_ACCOUNT=S98875005091
YUANTA_PASSWORD=你的登入密碼

# 登入模式：auto（預設：Windows 走系統憑證存放區、macOS/Linux 走 PFX 檔）| store | pfx
YUANTA_LOGIN_MODE=auto

# 憑證路徑與密碼（macOS/Linux 必填；Windows 若已匯入系統憑證存放區可留空，若 YUANTA_LOGIN_MODE=pfx 則必填）
YUANTA_CERT_PATH=
YUANTA_CERT_PASSWORD=

# 元大官方 SDK（YuantaSparkAPI.dll 所在目錄）；留空時自動偵測上層 YuantaSparkAPI_win-x64_Python
YUANTA_SDK_DIR=D:\Project\61230Yuanta\YuantaSparkAPI_win-x64_Python

# 選填：單次請求逾時秒數（預設 15）與元大 API log 輸出目錄（預設寫入 Skill 內 log/）
YUANTA_TIMEOUT_SEC=15
YUANTA_LOG_DIR=
```

### 6.2 `_client.py` 同步事件包裝與安全防護（核心架構）
1. **唯讀 API 白名單／黑名單守門**：
   - `SparkSession` 僅封裝唯讀查詢呼叫，絕不暴露任何 `Send*` / `Delete*` 方法。
   - 額外在程式碼與單元測試中檢查黑名單方法清單，確保 Skill 內所有腳本絕不引用任何下單或寫入 API。
2. **非同步 `OnResponse` → 同步等待流程**：
   - `Open(enumEnvironmentMode.PROD | UAT)` 後等待 `intMark == 0 and dwIndex == 1`（Connect）；若收到 `dwIndex in (2, 3, 4, 5)` 立即報錯。
   - `Login(...)` 後等待 `intMark == 1 and strIndex == "Login"`，檢查 `LoginStatus.MsgCode in ("0001", "00001")` 或 `Count > 0`；並記錄登入成功回傳的帳號清單。
   - 每次查詢（例如 `GetWatchListAll`）透過 `request(expected_index, call_fn, timeout=...)` 發送並等待對應 `intMark == 1 and strIndex == expected_index`；若收到 `intMark == 1 and strIndex == ""`（例如 `dwIndex == 5` 權限不足、`dwIndex == 9` 憑證異常、`dwIndex == 13/14` 頻率限制/停權），立即拋出結構化 `SparkAPIError(dw_index, message)`。
   - 結束時於 `finally` 區塊確實呼叫 `LogOut()` → `Close()` → `Dispose()`，避免殘留連線。
3. **日期與參數防呆**：
   - 元大日期格式多為 `yyyy/MM/dd`（如 `GetKLine`、`GetHisRealizedGainLoss`、`GetHisConditionStrategy`）；CLI 同時接受 `YYYY-MM-DD` 與 `YYYY/MM/DD` 並統一正規化為 `YYYY/MM/DD` 傳給 SDK。
   - `GetKLine` 依官方規格表檢查單次查詢區間限制（1 分 K ≤ 1 天、5/15/30/60 分 K ≤ 5 天、日 K ≤ 1 年、週 K ≤ 5 年、月 K ≤ 10 年），超過時提前提示不送出無效請求。

### 6.3 交給實作階段（Builder）決定的細節
- `pythonnet` 在本機無全域 `.NET 8` 時的精確 `clr_loader` 啟動參數（將在實作與環境驗證時實測決定，並同步更新 `setup.ps1` 與 `README.md`）。
- 各腳本 Markdown 表格的欄位排序、數值千分位格式化與空結果顯示文案。
- `tests/test_yuanta_spark_suite_skill.py` 的 Fake/Mock `.NET` 物件工廠實作細節。
- 實測 `PROD` 連線與證券帳號查 `TAIFEX` 期貨報價時的具體測試商品代號（依當月台指期近月代碼查詢 `FunctionList.xlsx` 股名檔或直接測 `TXF` 合約代碼，並把實測結果記錄在 `references/06-futures.md` 與回報給使用者）。
