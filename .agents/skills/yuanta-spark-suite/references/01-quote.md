# 01 / 即時報價、標的資訊、當日分時與分價量表（`query_quote.py`）

對應元大 SPARK API：
- `GetWatchListAll`（Function ID `500016`）：報價表快照，單次上限 600 檔。
- `GetStockInformation`（Function ID `20100027`）：標的資訊（當沖註記、融資券成數與餘額、警示）。
- `GetStkTickDetail`（Function ID `500012`）：當日分時明細。
- `GetStkClassifyPrice`（Function ID `500041`）：當日分價量表。

## 常用指令

```powershell
# 單檔或多檔上市報價快照
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 2885

# 上櫃股票報價快照
.\.venv\Scripts\python.exe scripts\query_quote.py 6488 --market TWOTC

# 標的資訊查詢（融資券、當沖註記）
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 --mode info

# 當日分時明細（預設顯示最新 30 筆）
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 --mode ticks --limit 50

# 當日分價量表
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 --mode classify

# 輸出結構化 JSON
.\.venv\Scripts\python.exe scripts\query_quote.py 2330 --json
```

## 注意事項
- **安控頻率**：報價類同 FunctionID 每秒最多發送 3 次；`GetWatchListAll` 單次最多 600 檔。
- **市場別 `--market`**：支援 `TWSE`（上市）、`TWOTC`（上櫃）、`TAIFEX`（期貨）、`TWEMERGING`（興櫃）、`TWSEODD`、`TWOTCODD`。
