---
name: yuanta-spark-suite
description: >-
  Use when the user asks to query Yuanta SPARK API data (元大證券 API, YuantaSparkAPI):
  Taiwan stock realtime quotes, stock info, intraday ticks, or price-volume breakdown
  (元大查股價, 即時報價, 分時明細, 分價量表), historical K-lines (歷史 K 線, 日K/分K),
  stock accounting (查庫存, 查持股, 銀行餘額, 交割款, 未實現損益, 已實現損益, 預繳/圈存查詢),
  intraday order/trade reports (當日委託回報, 成交回報), read-only condition strategies
  (現行條件單, 歷史條件單), or TAIFEX futures quote probing / futures accounting (期貨查價,
  台指期報價, 期貨權益數), or wants to transfer/install this portable Yuanta SPARK skill.
---

# Yuanta SPARK Suite (`yuanta-spark-suite`)

Portable, self-contained, **strictly read-only** 6-in-1 skill folder for Yuanta SPARK API (`YuantaSparkAPI.dll`, .NET 8 / `pythonnet`) covering realtime quotes, historical K-lines, stock accounting, intraday order/trade reports, read-only condition strategies, and TAIFEX futures quote probing / accounting.

## Quick Reference

Choose the Python interpreter: prefer this skill's own `.venv` (`.agents\skills\yuanta-spark-suite\.venv\Scripts\python.exe` on Windows, or `.agents/skills/yuanta-spark-suite/.venv/bin/python` on macOS/Linux) created via `setup.ps1`/`setup.sh`.

| Module | Purpose | Command | Reference |
| --- | --- | --- | --- |
| 01 即時報價與標的 | 報價快照 / 標的資訊 / 分時明細 / 分價量表 | `<py> scripts\query_quote.py 2330 2885 [--mode snapshot\|info\|ticks\|classify]` | [01-quote.md](./references/01-quote.md) |
| 02 歷史 K 線 | 上市櫃 1m~60m / D / W / M 歷史 K 線 | `<py> scripts\query_kline.py --symbol 2330 --timeframe D --from 2026-10-01 --to 2026-12-30` | [02-kline.md](./references/02-kline.md) |
| 03 現貨帳務與資金 | 庫存、銀行餘額、交割款、未實現/已實現、預繳/圈存 | `<py> scripts\query_accounting.py [--only summary\|inventory\|bank\|outlay\|unrealized\|realized\|prefunded\|earmark]` | [03-accounting.md](./references/03-accounting.md) |
| 04 當日委成回報 | 即時回報彙總 / 明細 / 委託成交綜合回報 | `<py> scripts\query_reports.py [--mode merge\|detail\|trade]` | [04-reports.md](./references/04-reports.md) |
| 05 條件單（唯讀） | 現行有效與歷史條件單策略查詢 | `<py> scripts\query_conditions.py [--mode all\|active\|history] [--strategy-type 6]` | [05-conditions.md](./references/05-conditions.md) |
| 06 期貨探測與帳務 | TAIFEX 期貨報價探測（`TXF1`/`TXFPM1`）與期貨帳務 | `<py> scripts\query_futures.py [--mode quote\|inventory\|ov-inventory\|equity\|spread]` | [06-futures.md](./references/06-futures.md) |

All six scripts accept `--json` for structured output and `--env-file <path>` to specify a custom `.env`.

## Procedure

1. **Verify `.env` and SDK directory** (scripts automatically check `<skill>/.env` first, then `<cwd>/.env`).
   - If neither exists, direct the user to run `setup.ps1` (Windows) or `setup.sh` (macOS/Linux) or follow [README.md](./README.md) to copy `.env.example` to `.env` and fill in `YUANTA_ENV`, `YUANTA_ACCOUNT`, `YUANTA_PASSWORD`, and `YUANTA_SDK_DIR` (plus `YUANTA_CERT_PATH` and `YUANTA_CERT_PASSWORD` when using `pfx` mode or macOS/Linux). Never ask the user to paste passwords into chat.
2. **Read the module's reference doc** under `references/` when you need exact strategy codes, K-line span limits, futures symbol rules, or optional flags.
3. **Run the matching bundled script** (never write ad-hoc `python -c` SDK calls).
   - Try sandboxed first; if Yuanta API network access, Windows certificate store access, or an external SDK/PFX path is blocked by the terminal sandbox, re-run the exact same command with `BypassSandbox: true`.
4. **Hard No-Order Safety Policy (Mandatory — No Exceptions):**
   - **基於測試安全性，全面停用所有真實下單、改刪單、條件單建立／刪除、預繳款項申請與股票圈存申請功能。**
   - **凡使用者下達任何下單或資金異動指令，一律拒絕執行，嚴禁呼叫 `SendStockOrder`、`SendEmgStockOrder`、`SendFutureOrder`、`SendFutureCombined`、`SendFutureApart`、`SendAlgoCOOdrStrategy`、`DeleteAlgoCOOdrStrategy`、`SendPrefundedMargin`、`SendStockEarmark`。**
   - 本 Skill 僅允許執行上述 6 支唯讀查詢腳本。

## Common Mistakes

- **Missing `.NET 8` runtime:** `YuantaSparkAPI.dll` targets `.NET 8.0`. If `coreclr` fails to load, install `.NET 8.0` SDK/Runtime and set `DOTNET_ROOT` if needed (see [README.md](./README.md)).
- **Wrong account prefix:** Securities accounts start with `S` + 4-digit branch + 7-digit account (12 chars, e.g. `S98875005091`); futures accounts start with `F` (18 chars).
- **K-line range exceeded:** `1m` max 1 day, `5m/15m/30m/60m` max 5 days, `D` max 1 year. Split longer queries.
- **Rate-limit triggered (`dwIndex=13` or `14`):** Stop immediately and do NOT retry rapidly; wait before issuing new queries.
- **Printing credentials:** Never echo `.env` values, passwords, or certificate passwords in command output or chat replies.
