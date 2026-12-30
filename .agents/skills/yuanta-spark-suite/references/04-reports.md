# 04 / 當日委成回報查詢（`query_reports.py`）

對應元大 SPARK 唯讀回報 API：
- `GetRealReportMerge`（`100016`）：當日即時回報彙總（預設）
- `GetRealReport`（`100020`）：當日即時回報逐筆明細
- `GetOrderTradeReport`（`20101018`）：當日委託與成交綜合回報

## 常用指令

```powershell
# 當日即時回報彙總（預設）
.\.venv\Scripts\python.exe scripts\query_reports.py

# 當日即時回報逐筆明細
.\.venv\Scripts\python.exe scripts\query_reports.py --mode detail

# 委託成交綜合回報（含委託表與成交表）
.\.venv\Scripts\python.exe scripts\query_reports.py --mode trade --json
```
