# 06 / 期貨報價探測與期貨唯讀帳務（`query_futures.py`）

對應元大 SPARK API：
- `GetWatchListAll` + `enumMarketType.TAIFEX`：期貨報價快照探測（支援台指近月日盤 `TXF1`、台指近月夜盤 `TXFPM1` 等元大報價代碼）
- `GetFutStoreSummary`（`201032013`）：國內期貨庫存總表
- `GetOVFutStoreSummary`（`201034018`）：國際期貨庫存總表
- `GetFutInterestStore`（`201042020`）：期貨權益數
- `GetFutSprStore`（`201032012`）：期貨複式單庫存明細

## 期貨報價代碼規則（元大 7xxx 變更後）
- **日盤**：3 碼商品 + 月份碼 + 西元年尾碼，近月為 `TXF1`（例：2026 年 12 月為 `TXFL6`）。
- **夜盤（PM 盤）**：3 碼商品 + `PM` + 月份碼 + 西元年尾碼，近月為 `TXFPM1`（例：2026 年 12 月為 `TXFPML6`）。

## 常用指令

```powershell
# 探測目前帳號是否可查詢 TAIFEX 期貨報價（預設 TXF1、TXFPM1）
.\.venv\Scripts\python.exe scripts\query_futures.py --mode quote --symbols TXF1 TXFPM1

# 期貨庫存與權益數（需期貨帳號 F...）
.\.venv\Scripts\python.exe scripts\query_futures.py --mode inventory
.\.venv\Scripts\python.exe scripts\query_futures.py --mode equity --currency TWD --json
```

> 若登入帳號僅為證券帳號且未開通期貨權限，遇到伺服器回傳 `dwIndex=5`（權限不足）時，本腳本會以結構化狀態回報而不會異常崩潰。
