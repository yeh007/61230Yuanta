# 05 / 條件單策略紀錄查詢（`query_conditions.py`，嚴格唯讀）

對應元大 SPARK 唯讀查詢 API：
- `GetConditionStrategy`（`100003`）：現行有效策略查詢（資料上限 200 筆；不含長效單）
- `GetHisConditionStrategy`（`100004`）：歷史策略查詢

## 策略類型代碼（`--strategy-type`）
| 代碼 | 類型 |
| --- | --- |
| `1` | 停損利 |
| `2` | 移動鎖利 |
| `3` | 二擇一 |
| `4` | 母子單 |
| `5` | 多條件 |
| `6` | 全部（預設） |

## 常用指令

```powershell
# 查詢現行有效 + 近 30 日歷史條件單
.\.venv\Scripts\python.exe scripts\query_conditions.py

# 只查現行有效條件單
.\.venv\Scripts\python.exe scripts\query_conditions.py --mode active --strategy-type 6

# 指定區間查詢歷史條件單（JSON 輸出）
.\.venv\Scripts\python.exe scripts\query_conditions.py --mode history --from 2026-12-01 --to 2026-12-30 --json
```

> **安全聲明**：本 Skill 嚴格禁止呼叫 `SendAlgoCOOdrStrategy`（新增條件單）與 `DeleteAlgoCOOdrStrategy`（刪除條件單）。若需建立或刪除條件單，請透過元大官方電子交易平台自行操作。
