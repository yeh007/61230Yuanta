# 02 / 歷史 K 線查詢（`query_kline.py`）

對應元大 SPARK API：`GetKLine`（Function ID `500017`），僅提供台股上市（`TWSE`）與上櫃（`TWOTC`）商品查詢。

## 支援週期與官方單次查詢上限

| `--timeframe` | `KLineType` 代碼 | 單次查詢上限 | 最大歷史區間 |
| --- | --- | --- | --- |
| `1m` | 0 | 1 天 | 20 天 |
| `5m` | 1 | 5 天 | 100 天 |
| `15m` | 2 | 5 天 | 100 天 |
| `30m` | 3 | 5 天 | 100 天 |
| `60m` | 4 | 5 天 | 100 天 |
| `D` | 11 | 1 年 | 10 年 |
| `W` | 12 | 5 年 | 10 年 |
| `M` | 13 | 10 年 | 10 年 |

## 常用指令

```powershell
# 台積電 (2330) 日 K
.\.venv\Scripts\python.exe scripts\query_kline.py --symbol 2330 --timeframe D --from 2026-10-01 --to 2026-12-30

# 5 分 K（區間不可超過 5 天）
.\.venv\Scripts\python.exe scripts\query_kline.py --symbol 2330 --timeframe 5m --from 2026-12-26 --to 2026-12-30

# 上櫃股票週 K + JSON 輸出
.\.venv\Scripts\python.exe scripts\query_kline.py --symbol 6488 --market TWOTC --timeframe W --from 2025-01-01 --to 2026-12-30 --json
```

## 注意事項
- **安控頻率**：`GetKLine` 每秒最多發送 1 次。
- CLI 同時接受 `YYYY-MM-DD` 與 `YYYY/MM/DD`，程式會自動轉為元大要求的 `yyyy/MM/dd`。
