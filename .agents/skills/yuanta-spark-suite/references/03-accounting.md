# 03 / 現貨帳務與資金查詢（`query_accounting.py`）

對應元大 SPARK 唯讀帳務 API（限證券帳號）：
- `GetStoreSummary`（`20103022`）：股票庫存綜合總表
- `GetBankBalance`（`201041014`）：交割銀行可用餘額
- `GetStkTransactionOutlay`（`201041010`）：近三交割日台幣交割款
- `GetUnrealizedGainLossDetail`（`201031018`）：個股未實現損益明細
- `GetHisRealizedGainLoss`（`201021011`）：歷史已實現損益
- `GetPrefundedMargin`（`100008`）：預繳款項查詢（10 秒內限 1 次）
- `GetStockEarmark`（`100009`）：股票圈存查詢（4 秒內限 1 次）

## 常用指令

```powershell
# 預設總覽：一次查詢庫存 + 銀行餘額 + 近三日交割款
.\.venv\Scripts\python.exe scripts\query_accounting.py

# 只查庫存或只查銀行餘額
.\.venv\Scripts\python.exe scripts\query_accounting.py --only inventory
.\.venv\Scripts\python.exe scripts\query_accounting.py --only bank

# 個股未實現損益明細
.\.venv\Scripts\python.exe scripts\query_accounting.py --only unrealized --symbol 2330 --market TWSE

# 歷史已實現損益
.\.venv\Scripts\python.exe scripts\query_accounting.py --only realized --from 2026-12-01 --to 2026-12-30

# 預繳款項 / 股票圈存（唯讀查詢）
.\.venv\Scripts\python.exe scripts\query_accounting.py --only prefunded
.\.venv\Scripts\python.exe scripts\query_accounting.py --only earmark
```

> 註：`--only summary` 採部分容錯設計，若銀行餘額因帳戶設定或銀行端權限回傳異常，仍會正常呈現庫存與交割款資訊。
