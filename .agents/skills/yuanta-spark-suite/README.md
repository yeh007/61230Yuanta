# Yuanta SPARK Suite — 可攜式 6 合 1 Skill 安裝與移轉手冊

本資料夾（`yuanta-spark-suite/`）是一個**完全自包含、可跨電腦移轉、嚴格唯讀**的元大證券 SPARK API（`YuantaSparkAPI.dll`, .NET 8 / `pythonnet`）研究工具包與 Antigravity Skill，整合六大唯讀查詢模組：

1. **01 / 即時報價與標的資訊**：報價表快照、標的資訊、當日分時明細、分價量表（[詳細說明](./references/01-quote.md)）
2. **02 / 歷史 K 線**：台股上市櫃 1/5/15/30/60 分 K、日/週/月 K（[詳細說明](./references/02-kline.md)）
3. **03 / 現貨帳務與資金**：庫存總表、銀行餘額、近三日交割款、未實現／已實現損益、預繳與圈存查詢（[詳細說明](./references/03-accounting.md)）
4. **04 / 當日委成回報**：即時回報彙總、明細與委託成交綜合回報（[詳細說明](./references/04-reports.md)）
5. **05 / 條件單紀錄（唯讀）**：現行有效與歷史條件單策略查詢（[詳細說明](./references/05-conditions.md)）
6. **06 / 期貨報價探測與帳務**：`TAIFEX` 期貨報價探測（`TXF1`/`TXFPM1`）與期貨庫存／權益數查詢（[詳細說明](./references/06-futures.md)）

> **安全聲明（嚴格唯讀）**：基於測試安全性，本 Skill 已全面停用所有真實下單、改刪單、條件單建立／刪除、預繳款項申請與股票圈存申請功能。凡有下單指令，一律不予執行；本套件僅提供唯讀查詢。

---

## 一、如何移轉安裝到其他電腦

### 1. 事前準備
- **Python 3.8 以上**（建議 Python 3.10 ～ 3.13）
- **.NET 8.0 SDK / Runtime**（`YuantaSparkAPI.dll` 為 .NET 8 開發，請至微軟官網安裝對應作業系統版本；若安裝後仍找不到，設定環境變數 `DOTNET_ROOT=C:\Program Files\dotnet\`）
- **元大官方 SPARK API 套件包**：例如 `YuantaSparkAPI_win-x64_Python\`（內含 `YuantaSparkAPI.dll` 及所有相依 `.dll`/`.so`/`.dylib`）
- 元大證券帳號（已完成 API 權限申請）與電子憑證：
  - **Windows**：憑證可匯入 Windows 個人憑證存放區（預設 2 參數登入），或指定 `.pfx` 路徑與密碼（`YUANTA_LOGIN_MODE=pfx`）
  - **macOS / Linux**：需提供 `.pfx` 絕對路徑與憑證密碼

### 2. 複製整個 `yuanta-spark-suite/` 資料夾
將整個 `yuanta-spark-suite/` 資料夾複製到目標電腦的任一 Antigravity Skill 探索路徑：
- **專案專屬**：`<你的專案>\.agents\skills\yuanta-spark-suite\`
- **全電腦共用**：`~/.gemini/config/skills/yuanta-spark-suite/`

> **注意**：複製時請**不要**將 `.env`、`.venv/`、`log/`、`.pfx` 或 67MB 的官方 DLL 包一起提交至 Git。

### 3. 一鍵安裝虛擬環境與 `pythonnet`

#### Windows (PowerShell)
```powershell
cd <路徑>\yuanta-spark-suite
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

#### macOS / Linux (Bash)
```bash
cd <路徑>/yuanta-spark-suite
bash ./setup.sh
```

### 4. 填寫 `.env` 設定檔
開啟 `yuanta-spark-suite/.env`（或專案根目錄 `.env`）並填入設定：

```env
YUANTA_ENV=PROD
YUANTA_ACCOUNT=S98875005091
YUANTA_PASSWORD=你的登入密碼
YUANTA_LOGIN_MODE=auto
YUANTA_CERT_PATH=
YUANTA_CERT_PASSWORD=
YUANTA_SDK_DIR=D:\Project\61230Yuanta\YuantaSparkAPI_win-x64_Python
YUANTA_TIMEOUT_SEC=15
```

> **Windows `.env` 填寫提醒**：
> - `YUANTA_ACCOUNT` 證券帳號為 `S` + 4 碼分公司 + 7 碼帳號（共 12 碼）。
> - Windows 預設 `YUANTA_LOGIN_MODE=auto` 會使用系統憑證存放區（`YUANTA_CERT_PATH` 可留空）；若想直接讀 `.pfx` 檔請改設 `YUANTA_LOGIN_MODE=pfx` 並填寫路徑與密碼。
> - Windows 路徑請**不要加雙引號 `"`**；密碼若含 `#`、`$` 或空白請用**單引號 `'...'`** 包起。

---

## 二、快速驗證與常用指令

```powershell
# 01 即時報價快照（台積電、元大金）
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 2885

# 02 歷史日 K 線
.\.venv\Scripts\python.exe scripts\query_kline.py --symbol 2330 --timeframe D --from 2026-10-01 --to 2026-12-30

# 03 現貨帳務總覽（庫存 + 銀行餘額 + 交割款）
.\.venv\Scripts\python.exe scripts\query_accounting.py

# 04 當日即時回報彙總
.\.venv\Scripts\python.exe scripts\query_reports.py

# 05 現行與歷史條件單（唯讀）
.\.venv\Scripts\python.exe scripts\query_conditions.py

# 06 期貨報價探測（TAIFEX 台指近月日盤/夜盤）
.\.venv\Scripts\python.exe scripts\query_futures.py --mode quote --symbols TXF1 TXFPM1
```

所有指令皆可加上 `--json` 輸出結構化 JSON。
