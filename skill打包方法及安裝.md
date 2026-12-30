# `yuanta-spark-suite` 可攜式 Skill 打包方法與新電腦安裝手冊

本文件完整說明如何將 `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\` 打包成**乾淨、不含帳密、不含本機 `.venv`、不含 67MB 官方二進位 DLL** 的壓縮檔，以及在新電腦從零完成 `.NET 8.0`、官方 SDK 包、`pythonnet` 環境建置、設定與唯讀驗收的詳細步驟。

---

## 一、打包內容檢查清單

### 必須包含的檔案
```text
yuanta-spark-suite/
├── SKILL.md                  # Antigravity Agent 自動觸發入口
├── README.md                 # 完整功能與安裝手冊
├── .env.example              # 環境變數範本（不含帳密）
├── .gitignore                # 防止 .env / .venv / *.pfx / log 被提交
├── requirements.txt          # Python 套件清單（pythonnet, python-dotenv, pytest）
├── setup.ps1                 # Windows 一鍵安裝腳本
├── setup.sh                  # macOS / Linux 一鍵安裝腳本
├── scripts/
│   ├── _client.py
│   ├── query_quote.py
│   ├── query_kline.py
│   ├── query_accounting.py
│   ├── query_reports.py
│   ├── query_conditions.py
│   └── query_futures.py
└── references/
    ├── 01-quote.md
    ├── 02-kline.md
    ├── 03-accounting.md
    ├── 04-reports.md
    ├── 05-conditions.md
    └── 06-futures.md
```

### 絕對不可打包進 Skill 壓縮檔的檔案（安全與跨機相容紅線）
- **`.env`**（含有您的元大帳號、登入密碼與憑證密碼）
- **`.venv/`**（綁定本機路徑且體積龐大，應在新電腦重新建立）
- **`scripts/__pycache__/`** 與 **`*.pyc`**
- **`*.pfx` / `*.p12` / `*.key`**（電子憑證私鑰）
- **`log/` / `Log/` / `*.log`**（元大 API 連線紀錄檔）
- **`YuantaSparkAPI_win-x64_Python/`**（約 67MB，且依 Windows / macOS / Linux 平台不同，請另行攜帶對應平台的官方 SDK 套件包，再由 `.env` 的 `YUANTA_SDK_DIR` 指向）

---

## 二、舊電腦一鍵乾淨打包（保留完整資料夾結構）

### Windows（PowerShell）
以下指令會先複製到暫存目錄、清除敏感與暫存檔後再壓縮，確保解壓縮後直接是完整的 `yuanta-spark-suite/` 資料夾：

```powershell
$src   = 'D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite'
$stage = Join-Path $env:TEMP 'yuanta-spark-suite-pkg'
$zip   = 'D:\Project\61230Yuanta\yuanta-spark-suite.zip'

if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
if (Test-Path $zip)   { Remove-Item $zip -Force }

$target = Join-Path $stage 'yuanta-spark-suite'
New-Item -ItemType Directory -Path $target -Force | Out-Null

foreach ($item in @('SKILL.md','README.md','.env.example','.gitignore','requirements.txt','setup.ps1','setup.sh','scripts','references')) {
    Copy-Item -Path (Join-Path $src $item) -Destination $target -Recurse -Force
}

Get-ChildItem -Path $target -Recurse -Include '__pycache__','*.pyc','*.log','*.pfx','*.p12','.env' -Force |
    Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

Compress-Archive -Path $target -DestinationPath $zip
Remove-Item $stage -Recurse -Force
Write-Host "打包完成：$zip"
```

### macOS / Linux（Bash）
```bash
cd /path/to/.agents/skills
zip -r yuanta-spark-suite.zip yuanta-spark-suite \
  -x "yuanta-spark-suite/.env" \
  -x "yuanta-spark-suite/.venv/*" \
  -x "yuanta-spark-suite/**/__pycache__/*" \
  -x "yuanta-spark-suite/**/*.pyc" \
  -x "yuanta-spark-suite/log/*" \
  -x "yuanta-spark-suite/*.log" \
  -x "yuanta-spark-suite/*.pfx"
```

> **選配（強烈建議一併帶走）**：
> 1. 將本專案的強制禁止下單規則 [no-real-orders.md](file:///D:/Project/61230Yuanta/.agents/rules/no-real-orders.md) 一起複製到新電腦的專案 `.agents/rules/no-real-orders.md`。
> 2. 另行準備對應目標作業系統的官方元大 SDK 套件（Windows 為 `YuantaSparkAPI_win-x64_Python.zip`），解壓後保留完整目錄。

---

## 三、新電腦完整安裝方法

### 步驟 1：確認前置環境（Python、.NET 8.0 與元大憑證）

1. **檢查 Python 版本（須為 64 位元 Python 3.8 以上，建議 3.10 ～ 3.13）**：
   ```powershell
   python --version
   python -c "import platform; print(platform.architecture())"
   ```
   預期看到 `('64bit', ...)`。若尚未安裝，請至 [python.org](https://www.python.org/downloads/) 安裝 64 位元版本並勾選「Add python.exe to PATH」。

2. **安裝系統 .NET 8.0 SDK / Runtime（必要）**：
   - `YuantaSparkAPI.dll` 為 .NET 8 開發，且 `pythonnet` 無法直接載入官方包內的 self-contained runtimeconfig，**必須安裝系統層 .NET 8.0 SDK（x64）**：
     https://dotnet.microsoft.com/download/dotnet/8.0
   - 安裝後重新開啟終端機驗證：
     ```powershell
     dotnet --list-runtimes
     ```
     預期看到 `Microsoft.NETCore.App 8.0.x` 與 `Microsoft.AspNetCore.App 8.0.x`。

3. **準備元大官方 SDK 目錄與電子憑證**：
   - 將元大官方套件（例如 `YuantaSparkAPI_win-x64_Python.zip`）解壓到固定目錄（例如 `D:\Project\Yuanta\YuantaSparkAPI_win-x64_Python\`），**解壓後的整個資料夾請勿刪除**（內含 `YuantaSparkAPI.dll` 與相依原生 DLL）。
   - 確認帳號已完成元大「應用程式介面（API）服務申請暨委託交易風險預告書」簽署，並開通 **SparkAPI 正式環境（PROD）權限**。
   - **Windows**：憑證可匯入 Windows 個人憑證存放區（`YUANTA_LOGIN_MODE=store` / `auto`），或直接指定 `.pfx` 檔案路徑與密碼（`YUANTA_LOGIN_MODE=pfx`）。
   - **macOS / Linux**：必須使用 `.pfx` 絕對路徑與憑證密碼。

---

### 步驟 2：解壓縮並放置到 Antigravity Skill 路徑

依需求擇一放置：

| 安裝範圍 | Windows 目標路徑 | macOS / Linux 目標路徑 | 適用情境 |
| --- | --- | --- | --- |
| **全電腦共用（推薦）** | `C:\Users\<你的帳號>\.gemini\config\skills\` | `~/.gemini/config/skills/` | 任何專案對話皆自動載入此 Skill |
| **單一專案專屬** | `<新專案>\.agents\skills\` | `<新專案>/.agents/skills/` | 僅在該專案工作區內啟用 |

#### 解壓縮指令範例（以 Windows 全電腦共用為例）
```powershell
$dest = Join-Path $env:USERPROFILE '.gemini\config\skills'
New-Item -ItemType Directory -Path $dest -Force | Out-Null
Expand-Archive -Path '.\yuanta-spark-suite.zip' -DestinationPath $dest -Force
```
解壓完成後，請確認 `SKILL.md` 位於：
`C:\Users\<你的帳號>\.gemini\config\skills\yuanta-spark-suite\SKILL.md`（不可多包一層資料夾）。

#### macOS / Linux 解壓指令
```bash
mkdir -p ~/.gemini/config/skills
unzip -o yuanta-spark-suite.zip -d ~/.gemini/config/skills
```

---

### 步驟 3：建立獨立 `.venv` 並安裝 `pythonnet` 套件

#### 方式 A：使用一鍵安裝腳本（推薦）
- **Windows (PowerShell)**：
  ```powershell
  cd "$env:USERPROFILE\.gemini\config\skills\yuanta-spark-suite"
  powershell -ExecutionPolicy Bypass -File .\setup.ps1
  ```
- **macOS / Linux (Bash)**：
  ```bash
  cd ~/.gemini/config/skills/yuanta-spark-suite
  bash ./setup.sh
  ```

腳本會自動完成 5 件事：檢查 Python → 檢查 `.NET 8` → 建立獨立 `.venv` → 安裝 `pythonnet`、`python-dotenv`、`pytest` → 若尚無 `.env` 則自動由 `.env.example` 複製一份。

#### 方式 B：手動逐步安裝（若無法執行 PowerShell 腳本）
```powershell
cd "$env:USERPROFILE\.gemini\config\skills\yuanta-spark-suite"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

---

### 步驟 4：填寫 `.env` 設定檔

開啟 `yuanta-spark-suite\.env` 並填入個人資訊（**絕對不要貼到聊天室或提交至 Git**）：

```env
# 環境模式：PROD（正式環境）或 UAT（測試環境）
YUANTA_ENV=PROD

# 登入帳號：證券為 S + 4碼分公司 + 7碼帳號（共 12 碼，例如 S98875005091）；期貨為 F + 17碼
YUANTA_ACCOUNT=S98875005091
YUANTA_PASSWORD='你的登入密碼'

# 登入模式：auto（Windows 走系統憑證存放區、macOS/Linux 走 PFX 檔）| store | pfx
YUANTA_LOGIN_MODE=pfx

# 若 YUANTA_LOGIN_MODE=pfx（或 macOS/Linux），必填 .pfx 絕對路徑與憑證密碼
# Windows 路徑請不要加雙引號 "；若密碼含 #、$ 或空白，請用單引號 '...' 包起來
YUANTA_CERT_PATH=C:\Path\To\YourCert.pfx
YUANTA_CERT_PASSWORD='你的憑證密碼'

# 元大官方 SDK（YuantaSparkAPI.dll 所在目錄）
YUANTA_SDK_DIR=D:\Project\61230Yuanta\YuantaSparkAPI_win-x64_Python

# 選填：單次請求逾時秒數（預設 15）與元大 API log 輸出目錄
YUANTA_TIMEOUT_SEC=15
YUANTA_LOG_DIR=
```

> **`.env` 讀取優先順序**：`--env-file <指定路徑>` → `yuanta-spark-suite/.env` → 當前工作目錄 `.env`。
> 若您把帳密填在專案根目錄 `.env`，請刪除空白的 `yuanta-spark-suite\.env`，否則空白檔案會優先被讀到而報 `Missing required environment variable: YUANTA_ACCOUNT`。

---

### 步驟 5：安裝後驗收（5 步唯讀測試）

在 `yuanta-spark-suite` 資料夾內依序執行：

```powershell
# 1. 離線語法與環境檢查（不連網）
.\.venv\Scripts\python.exe scripts\query_quote.py --help

# 2. 驗證 .NET 8 與 YuantaSparkAPI.dll 載入（不連網）
.\.venv\Scripts\python.exe -c "import sys; from pathlib import Path; sys.path.insert(0, 'scripts'); import _client; cfg = _client.load_config(); sdk = _client.load_yuanta_sdk(cfg.sdk_dir); print('SDK OK:', sdk.YuantaSparkAPITrader)"

# 3. 台股即時報價快照（台積電、元大金）
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 2885

# 4. 現貨帳務總覽（庫存 + 銀行餘額 + 近三日交割款）
.\.venv\Scripts\python.exe scripts\query_accounting.py

# 5. 期貨報價探測（TAIFEX 台指近月日盤/夜盤）
.\.venv\Scripts\python.exe scripts\query_futures.py --mode quote --symbols TXF1 TXFPM1
```

若要確認 Antigravity 已自動載入此 Skill，只要重新開啟一個新對話並詢問「用元大查 2330 報價」或「查元大庫存與交割款」，Agent 即會自動觸發 `yuanta-spark-suite` 執行唯讀查詢。

---

## 四、常見安裝與連線排查

| 現象 | 原因與解法 |
| --- | --- |
| `0x80008093: InvalidConfigFile` 或 `Failed to initialize .NET 8 (coreclr)` | 本機尚未安裝系統 **.NET 8.0 SDK/Runtime**，或系統 PATH 找不到 `dotnet`。請安裝 .NET 8.0（x64），必要時新增系統環境變數 `DOTNET_ROOT=C:\Program Files\dotnet\` 後重開終端機。 |
| `YuantaSparkAPI.dll not found under YUANTA_SDK_DIR` | 請確認 `YUANTA_SDK_DIR` 指向已解壓的 `YuantaSparkAPI_win-x64_Python` 目錄，且該目錄未被刪除。 |
| `Missing required environment variable: YUANTA_ACCOUNT` | 請確認 `yuanta-spark-suite\.env` 已填寫；若帳密寫在專案根目錄 `.env`，請刪除空白的 `yuanta-spark-suite\.env` 或改加 `--env-file <路徑>`。 |
| `Yuanta login failed (MsgCode=0112): 無此權限使用此功能(0)` | 帳號尚未在元大後台開通 **SparkAPI 正式環境權限**（或尚未簽署 API 風險預告書）。請聯繫所屬營業員確認開通狀態，切勿重複快速重試登入。 |
| `dwIndex=13`（使用頻率限制）或 `dwIndex=14`（停權觸發） | 觸發元大安控頻率上限（報價/帳務每秒 3 次、K 線每秒 1 次、登入失敗每 4 秒 1 次）。請立即停止重試並等待解鎖。 |
| 密碼含 `#`、`$` 或空白導致登入失敗 | 請用**單引號 `'...'`** 包住 `YUANTA_PASSWORD` 與 `YUANTA_CERT_PASSWORD`。 |
