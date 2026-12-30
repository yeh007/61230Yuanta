# Yuanta SPARK Suite (`yuanta-spark-suite`) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a strictly read-only, portable, self-contained Antigravity Skill (`yuanta-spark-suite`) and test sandbox under `D:\Project\61230Yuanta\` wrapping Yuanta SPARK API (`YuantaSparkAPI.dll`, .NET 8 / `pythonnet`), with 6 read-only CLI query modules, Markdown/`--json` output, full `references/*.md`, offline unit tests, and live PROD verification (including testing whether a securities-only account can query `TAIFEX` futures quotes).

**Architecture:** Single self-contained Skill folder `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\` plus workspace-level safety rule `D:\Project\61230Yuanta\.agents\rules\no-real-orders.md` and offline unit tests `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`. Official 67MB .NET DLL package (`YuantaSparkAPI_win-x64_Python`) stays external and is pointed to by `YUANTA_SDK_DIR`. `_client.py` bridges `pythonnet` (`coreclr`) and Yuanta's async `OnResponse` callback into a short-lived synchronous `SparkSession` context manager (`Open -> Login -> request -> LogOut -> Close -> Dispose`).

**Tech Stack:** Python 3.8+ (tested on 3.13.6), `pythonnet>=3.0.3`, `python-dotenv>=1.0.0`, `pytest`, `.NET 8.0` runtime (`coreclr`), Yuanta SPARK API (`YuantaSparkAPI.dll`).

**Spec:** `D:\Project\61230Yuanta\docs\superpowers\specs\2026-12-30-yuanta-spark-suite-skill-design.md`

## Global Constraints
- Project root is `D:\Project\61230Yuanta\`; do not modify `d:\Project\61228Fuban\`.
- Strict no-real-order policy: NEVER import, reference, or invoke `SendStockOrder`, `SendEmgStockOrder`, `SendFutureOrder`, `SendFutureCombined`, `SendFutureApart`, `SendAlgoCOOdrStrategy`, `DeleteAlgoCOOdrStrategy`, `SendPrefundedMargin`, or `SendStockEarmark`.
- Default `YUANTA_ENV=PROD`; support `PROD` and `UAT` (case-insensitive, normalized to uppercase).
- Account format: securities `S` + 11 chars (12 total, e.g. `S98875005091`) or futures `F` + 17 chars (18 total).
- Login mode `YUANTA_LOGIN_MODE`: `auto` (default: Windows uses 2-arg `Login(account, password)` via Windows cert store; non-Windows uses 4-arg `Login(cert_path, cert_password, account, password)`), `store`, or `pfx`.
- Never print passwords or cert passwords in `repr()`, logs, stdout, stderr, or JSON output.
- All 6 query scripts must support default Markdown table output, `--json`, and `--env-file <path>`.
- Rate limits: stop immediately without retrying on `dwIndex == 13` (rate limit triggered) or `dwIndex == 14` (account suspended); enforce official `GetKLine` range limits (`1m`: 1d, `5m/15m/30m/60m`: 5d, `D`: 366d, `W`: 1827d, `M`: 3653d) and `GetWatchListAll` max 600 symbols per call.
- Date CLI inputs accept both `YYYY-MM-DD` and `YYYY/MM/DD`, normalized to `YYYY/MM/DD` for Yuanta SDK.

## Review Focus
1. **Windows `.NET` `Cost` reflection quirk in `GetUnrealizedGainLossDetail`**: In `YSendOrder.py`, `Cost` may be a non-public C# field requiring `GetType().GetField('Cost', ...)` on real .NET objects while Python mocks expose `.Cost` directly; `query_accounting.py` must handle both cleanly without crashing.
2. **`GetHisConditionStrategy` SDK property typo (`TermiateDate`)**: Official SDK spells it `TermiateDate` (missing `n`); `query_conditions.py` must read `TermiateDate` (falling back to `TerminateDate` if ever fixed).
3. **Unauthorized `TAIFEX` / futures query from a securities-only account**: Server may respond with `intMark == 1, strIndex == "", dwIndex == 5` (權限不足) or an empty `QueryWatchList`; `query_futures.py` must report the exact permission status and `dwIndex`/message gracefully instead of crashing with an unhandled exception.
4. **Missing `.env`, invalid `YUANTA_SDK_DIR`, or missing `.NET 8` runtime**: `_client.py` must raise clear `ConfigError` / `SparkRuntimeError` messages with actionable setup steps and never leak credentials.
5. **Rate-limit / disconnect / timeout during `OnResponse` wait**: If `OnResponse` delivers `intMark == 0, dwIndex in (2, 3, 4, 5)` or `intMark == 1, dwIndex in (3, 4, 5, 9, 13, 14)` or times out, `SparkSession.request()` must unblock promptly, raise `SparkAPIError` / `TimeoutError`, and still run `LogOut`/`Close`/`Dispose` in `finally`.

---

### Task 1: Workspace Safety Rule, `.gitignore`, `.env.example` & Portable Skill Scaffold

**Files:**
- Create: `D:\Project\61230Yuanta\.gitignore`
- Create: `D:\Project\61230Yuanta\.env.example`
- Create: `D:\Project\61230Yuanta\.agents\rules\no-real-orders.md`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\.gitignore`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\.env.example`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\requirements.txt`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\setup.ps1`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\setup.sh`

**Interfaces:**
- Produces: Workspace rule `no-real-orders.md` (frontmatter `trigger: always_on`), `.env.example` defining `YUANTA_ENV`, `YUANTA_ACCOUNT`, `YUANTA_PASSWORD`, `YUANTA_LOGIN_MODE`, `YUANTA_CERT_PATH`, `YUANTA_CERT_PASSWORD`, `YUANTA_SDK_DIR`, `YUANTA_TIMEOUT_SEC`, `YUANTA_LOG_DIR`, and `setup.ps1`/`setup.sh` bootstrapping `.venv`.

- [ ] **Step 1: Write scaffold & safety-rule verification test**
Create `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py` with tests asserting:
- `no-real-orders.md` exists, has `trigger: always_on`, and lists all 9 forbidden Yuanta write/order APIs.
- `.env.example` in both root and skill directory contains `YUANTA_ENV=PROD`, `YUANTA_ACCOUNT=`, `YUANTA_PASSWORD=`, `YUANTA_LOGIN_MODE=auto`, `YUANTA_CERT_PATH=`, `YUANTA_CERT_PASSWORD=`, `YUANTA_SDK_DIR=`.
- `.gitignore` in root and skill ignores `.env`, `.venv/`, `*.pfx`, `log/`, `__pycache__/`.
- `setup.ps1`, `setup.sh`, `requirements.txt` exist and `requirements.txt` pins `pythonnet` and `python-dotenv`.

- [ ] **Step 2: Run pytest to verify it fails**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "scaffold or rule" -v`
Expected: FAIL because files do not exist yet.

- [ ] **Step 3: Create all Task 1 files**
- Write `no-real-orders.md` banning all 9 Yuanta write/order APIs (`SendStockOrder`, `SendEmgStockOrder`, `SendFutureOrder`, `SendFutureCombined`, `SendFutureApart`, `SendAlgoCOOdrStrategy`, `DeleteAlgoCOOdrStrategy`, `SendPrefundedMargin`, `SendStockEarmark`) for both `PROD` and `UAT`.
- Write root `.gitignore` (also ignoring `YuantaSparkAPI_win-x64_Python/` and `*.zip`), skill `.gitignore`, `.env.example` (root + skill), `requirements.txt` (`pythonnet>=3.0.3`, `python-dotenv>=1.0.0`), `setup.ps1` (creates `.venv`, installs requirements, checks `.NET 8` / `YuantaSparkAPI.dll`, copies `.env.example` to `.env` if absent), and `setup.sh` (macOS/Linux equivalent).

- [ ] **Step 4: Run pytest to verify Task 1 passes**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "scaffold or rule" -v`
Expected: PASS.

---

### Task 2: Self-Contained `_client.py` (Config, .NET Loader, Sync `OnResponse` Wrapper, Guardrails)

**Files:**
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\_client.py`
- Modify: `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`

**Interfaces:**
- Consumes: `.env` keys defined in Task 1.
- Produces:
  - `SKILL_ROOT: Path`
  - `FORBIDDEN_WRITE_METHODS: tuple[str, ...]` (the 9 banned Yuanta API names)
  - `MARKET_TYPE_MAP: dict[str, str]` (`TWSE`, `TWOTC`, `TAIFEX`, `TWEMERGING`, `TWSEODD`, `TWOTCODD`)
  - `ConfigError(ValueError)`, `SparkRuntimeError(RuntimeError)`, `SparkAPIError(RuntimeError)` (with `.dw_index: int | None` and `.api_message: str`)
  - `SparkConfig` (frozen dataclass with `repr=False` on `account`, `password`, `cert_password`; fields: `env`, `account`, `password`, `login_mode`, `cert_path: Path | None`, `cert_password: str | None`, `sdk_dir: Path`, `timeout_sec: float`, `log_dir: Path | None`)
  - `resolve_env_file(env_file=None, *, skill_root=SKILL_ROOT, cwd=None) -> Path | None`
  - `resolve_sdk_dir(raw_sdk_dir: str | None, *, skill_root=SKILL_ROOT, cwd=None) -> Path`
  - `load_config(env_file=None, *, skill_root=SKILL_ROOT, cwd=None, check_paths: bool = True, platform_name: str | None = None) -> SparkConfig`
  - `normalize_date(raw: str) -> str` (accepts `YYYY-MM-DD` or `YYYY/MM/DD`, validates calendar date, returns `YYYY/MM/DD`)
  - `load_yuanta_sdk(sdk_dir: Path) -> Any` (loads `coreclr` via `pythonnet.load("coreclr")` with fallback to `clr_loader.get_coreclr(runtime_config=...)`, adds `sdk_dir` to `sys.path` and `os.add_dll_directory`, calls `clr.AddReference("YuantaSparkAPI")`, returns namespace object exposing `YuantaOneAPI` classes & `System.Collections.Generic.List`)
  - `SparkSession(config: SparkConfig, *, sdk_bundle: Any | None = None, throttle_sec: float = 0.5)`: context manager with `connect_and_login()`, `request(expected_index: str, call_fn: Callable[[Any], Any], *, timeout: float | None = None) -> Any`, `close()`, exposing `.account`, `.login_accounts`, `.sdk`, `.trader`.

- [ ] **Step 1: Write failing unit tests for `_client.py`**
Add tests in `tests/test_yuanta_spark_suite_skill.py` covering:
- `resolve_env_file` priority: explicit `--env-file` > `skill/.env` > `cwd/.env`.
- `load_config` validates `YUANTA_ENV` (`PROD`/`UAT`), hides `account`/`password`/`cert_password` in `repr(cfg)`, enforces `cert_path` + `cert_password` when `login_mode == "pfx"` or on non-Windows `auto`, allows empty cert on Windows `store`/`auto`.
- `normalize_date` accepts `2026-12-30` and `2026/12/30` -> `"2026/12/30"`, rejects `20261230` or invalid dates like `2026-02-30`.
- `SparkSession` with a Fake `YuantaSparkAPITrader` that triggers `OnResponse` callbacks:
  - Happy path: `Open` -> `intMark=0, dwIndex=1` -> `Login` -> `intMark=1, strIndex="Login"` -> `request("GetWatchListAll", ...)` -> returns payload -> `__exit__` calls `LogOut`, `Close`, `Dispose`.
  - Error path: `intMark=1, strIndex="", dwIndex=5` raises `SparkAPIError(dw_index=5)` and still cleans up.
  - Rate-limit path: `dwIndex=13` or `14` raises `SparkAPIError` immediately without retrying.
  - Disconnect path: `intMark=0, dwIndex=3` raises `SparkAPIError`.
  - Timeout path: no response raises `TimeoutError` and still cleans up.
  - Login mode path: Windows `store` calls 2-arg `Login(account, password)`; `pfx` calls 4-arg `Login(str(cert_path), cert_password, account, password)`.

- [ ] **Step 2: Run pytest to verify Task 2 tests fail**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "client or session or config or normalize_date" -v`
Expected: FAIL (`ModuleNotFoundError: No module named '_client'`).

- [ ] **Step 3: Implement `scripts/_client.py`**
Implement all exported interfaces above, including clean `format_markdown_table(headers, rows)` helper and `safe_float`/`safe_int`/`format_yuanta_date`/`format_yuanta_time` utilities shared by query scripts. Ensure zero references to any write/order API.

- [ ] **Step 4: Run pytest to verify Task 2 passes**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "client or session or config or normalize_date" -v`
Expected: PASS.

---

### Task 3: Module 01 (`query_quote.py`) & Module 02 (`query_kline.py`) + References

**Files:**
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_quote.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_kline.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\01-quote.md`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\02-kline.md`
- Modify: `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`

**Interfaces:**
- Consumes: `_client.py` (`load_config`, `SparkSession`, `normalize_date`, `format_markdown_table`).
- Produces:
  - `query_quote.py`: CLI `query_quote.py [--mode snapshot|info|ticks|classify] [--market TWSE|TWOTC|TAIFEX|TWEMERGING] [--tick-type 1|2] [--limit 30] [--json] [--env-file PATH] SYMBOLS...`
    - `fetch_quote_snapshot(session, symbols, market="TWSE") -> list[dict]` (enforces <= 600 symbols)
    - `fetch_stock_info(session, symbols, market="TWSE") -> list[dict]`
    - `fetch_tick_detail(session, symbol, market="TWSE", tick_type=1) -> list[dict]`
    - `fetch_classify_price(session, symbol, market="TWSE") -> list[dict]`
  - `query_kline.py`: CLI `query_kline.py --symbol 2330 [--market TWSE|TWOTC] [--timeframe 1m|5m|15m|30m|60m|D|W|M] --from YYYY-MM-DD --to YYYY-MM-DD [--limit 50] [--json] [--env-file PATH]`
    - `KLINE_TYPE_MAP = {"1m": 0, "5m": 1, "15m": 2, "30m": 3, "60m": 4, "D": 11, "W": 12, "M": 13}`
    - `validate_kline_range(timeframe: str, start_date: str, end_date: str) -> tuple[str, str]` (enforces official single-query limits: `1m` <= 1d, `5m..60m` <= 5d, `D` <= 366d, `W` <= 1827d, `M` <= 3653d; rejects `start > end`)
    - `fetch_kline(session, symbol, market, timeframe, start_date, end_date) -> list[dict]`

- [ ] **Step 1: Write failing unit tests for `query_quote.py` and `query_kline.py`**
Add tests asserting:
- `query_quote.py` snapshot/info/ticks/classify parse mock .NET response lists into Markdown tables and `--json` payloads; rejects > 600 symbols in snapshot mode.
- `query_kline.py` `validate_kline_range` accepts valid ranges and raises `ValueError` for `1m` > 1 day, `5m` > 5 days, `D` > 1 year, or `start > end`; `fetch_kline` formats timestamps and OHLCV rows in Markdown and `--json`.

- [ ] **Step 2: Run pytest to verify Task 3 tests fail**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "quote or kline" -v`
Expected: FAIL.

- [ ] **Step 3: Implement `query_quote.py`, `query_kline.py`, `references/01-quote.md`, `references/02-kline.md`**

- [ ] **Step 4: Run pytest to verify Task 3 passes**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "quote or kline" -v`
Expected: PASS.

---

### Task 4: Module 03 (`query_accounting.py`) & Module 04 (`query_reports.py`) + References

**Files:**
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_accounting.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_reports.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\03-accounting.md`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\04-reports.md`
- Modify: `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`

**Interfaces:**
- Consumes: `_client.py`.
- Produces:
  - `query_accounting.py`: CLI `query_accounting.py [--only summary|inventory|bank|outlay|unrealized|realized|prefunded|earmark] [--symbol 2330] [--market TWSE|TWOTC] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--json] [--env-file PATH]`
    - `summary` (default) queries `GetStoreSummary` + `GetBankBalance` + `GetStkTransactionOutlay` sequentially with throttle delay, tolerating partial failure (e.g. bank balance error message) so inventory still displays.
    - `unrealized` reads `Cost` via reflection fallback (`GetType().GetField("Cost", ...)` -> `getattr(item, "Cost", None)`).
    - `realized` requires `--from` and `--to`.
  - `query_reports.py`: CLI `query_reports.py [--mode merge|detail|trade] [--json] [--env-file PATH]`
    - `merge` -> `GetRealReportMerge`, `detail` -> `GetRealReport`, `trade` -> `GetOrderTradeReport(False, account)`.

- [ ] **Step 1: Write failing unit tests for `query_accounting.py` and `query_reports.py`**
Add tests asserting:
- `query_accounting.py` parses `GetStoreSummary`, `GetBankBalance`, `GetStkTransactionOutlay`, `GetUnrealizedGainLossDetail` (both `.Cost` attribute and `GetType().GetField("Cost")` reflection mock), `GetHisRealizedGainLoss`, `GetPrefundedMargin`, `GetStockEarmark`; partial failure on `GetBankBalance` still prints inventory section.
- `query_reports.py` parses `GetRealReport`, `GetRealReportMerge`, `GetOrderTradeReport` (`StkOrderList` + `StkTradeList`) in Markdown and `--json`.

- [ ] **Step 2: Run pytest to verify Task 4 tests fail**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "accounting or reports" -v`
Expected: FAIL.

- [ ] **Step 3: Implement `query_accounting.py`, `query_reports.py`, `references/03-accounting.md`, `references/04-reports.md`**

- [ ] **Step 4: Run pytest to verify Task 4 passes**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "accounting or reports" -v`
Expected: PASS.

---

### Task 5: Module 05 (`query_conditions.py`) & Module 06 (`query_futures.py`) + References

**Files:**
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_conditions.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\scripts\query_futures.py`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\05-conditions.md`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\references\06-futures.md`
- Modify: `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`

**Interfaces:**
- Consumes: `_client.py`.
- Produces:
  - `query_conditions.py`: CLI `query_conditions.py [--mode all|active|history] [--strategy-type 1|2|3|4|5|6] [--symbol ""] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--json] [--env-file PATH]`
    - Always appends read-only reminder notice in Markdown output and `"notice"` field in `--json` output.
    - Reads `TermiateDate` (with `TerminateDate` fallback) for `GetHisConditionStrategy`.
  - `query_futures.py`: CLI `query_futures.py [--mode quote|inventory|ov-inventory|equity|spread] [--symbols TXF1 TXFPM1] [--currency TWD] [--json] [--env-file PATH]`
    - `quote` (default) probes `GetWatchListAll` with `enumMarketType.TAIFEX` using the configured account (even if securities `S...`), reporting clearly whether quotes succeeded, returned empty, or returned permission denied (`dwIndex=5`).
    - `inventory`/`ov-inventory`/`equity`/`spread` gracefully catch `SparkAPIError` (e.g. `dwIndex=5` when futures account is not opened) and output a structured status report instead of crashing.

- [ ] **Step 1: Write failing unit tests for `query_conditions.py` and `query_futures.py`**
Add tests asserting:
- `query_conditions.py` queries active & history strategies, handles `TermiateDate`, includes read-only safety reminder in both Markdown and `--json`.
- `query_futures.py` handles (a) successful `TAIFEX` quote (`TXF1`), (b) permission-denied `SparkAPIError(dw_index=5)` gracefully with `permission_denied` status in Markdown and `--json`, and (c) `inventory`/`equity` responses.

- [ ] **Step 2: Run pytest to verify Task 5 tests fail**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "conditions or futures" -v`
Expected: FAIL.

- [ ] **Step 3: Implement `query_conditions.py`, `query_futures.py`, `references/05-conditions.md`, `references/06-futures.md`**

- [ ] **Step 4: Run pytest to verify Task 5 passes**
Run: `pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -k "conditions or futures" -v`
Expected: PASS.

---

### Task 6: `SKILL.md`, `README.md`, Static Safety Audit, Full Test Run & Live Environment Verification

**Files:**
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\SKILL.md`
- Create: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\README.md`
- Modify: `D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py`

**Interfaces:**
- Produces: Complete Antigravity Skill entry `SKILL.md` (frontmatter `name: yuanta-spark-suite`, `description: Use when...` <= 1024 chars, Quick Reference table, Procedure, Hard No-Order Safety Policy, Common Mistakes) and portability manual `README.md`.

- [ ] **Step 1: Write static security audit & skill metadata tests**
Add tests in `tests/test_yuanta_spark_suite_skill.py` verifying:
- `SKILL.md` frontmatter has `name: yuanta-spark-suite` and `description` starting with `Use when` (<= 1024 chars).
- None of the `.py` files under `.agents/skills/yuanta-spark-suite/scripts/` call any of the 9 forbidden write/order methods (AST / regex scan excluding `_client.py`'s `FORBIDDEN_WRITE_METHODS` constant).
- All 6 `references/*.md` files exist and are linked from `SKILL.md`.

- [ ] **Step 2: Create `SKILL.md` and `README.md`**

- [ ] **Step 3: Run `setup.ps1` in `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\` and run full pytest suite**
Run: `D:\Project\61230Yuanta\.agents\skills\yuanta-spark-suite\.venv\Scripts\python.exe -m pytest D:\Project\61230Yuanta\tests\test_yuanta_spark_suite_skill.py -v`
Expected: All tests PASS.

- [ ] **Step 4: Test `.NET 8` / `pythonnet` loading against real `YuantaSparkAPI.dll`**
Verify whether `load_yuanta_sdk()` loads `YuantaSparkAPI.dll` using the bundled `coreclr.dll` or requires installing `.NET 8.0` runtime.
- If `.env` is configured by the user (PROD securities account), run read-only live checks (`query_quote.py 2330`, `query_accounting.py`, `query_futures.py --mode quote --symbols TXF1 TXFPM1`) and report the exact `TAIFEX` futures quote permission result.
- If `.env` is not yet filled in or `.NET 8` needs installing, report exact next steps to the user so they can fill in `.env` (never pasting passwords in chat) and trigger the live verification.
