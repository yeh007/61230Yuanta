# 元大 SPARK API（`yuanta-spark-suite`）測試沙盒與可攜式唯讀 Skill

本專案為元大證券 SPARK API（`YuantaSparkAPI.dll`, .NET 8 / `pythonnet`）之**嚴格唯讀測試沙盒**，內含可整包複製移轉到其他電腦使用的 Antigravity Skill（[.agents/skills/yuanta-spark-suite/](file:///D:/Project/61230Yuanta/.agents/skills/yuanta-spark-suite/README.md)）與全域禁止下單安全規則（[.agents/rules/no-real-orders.md](file:///D:/Project/61230Yuanta/.agents/rules/no-real-orders.md)）。

## 六大唯讀功能模組

| 模組 | 腳本 | 主要功能 | 常用範例 |
| --- | --- | --- | --- |
| **01 即時報價與標的資訊** | `.agents/skills/yuanta-spark-suite/scripts/query_quote.py` | 查詢台股即時報價快照（`GetWatchListAll`，單次上限 600 檔）、標的資訊（`GetStockInformation`）、當日分時明細（`GetStkTickDetail`）與分價量表（`GetStkClassifyPrice`） | `scripts\query_quote.py 2330 2885` |
| **02 歷史 K 線** | `.agents/skills/yuanta-spark-suite/scripts/query_kline.py` | 查詢台股上市櫃 1/5/15/30/60 分 K、日/週/月 K（`GetKLine`），內建官方單次查詢區間防呆與日期正規化 | `scripts\query_kline.py --symbol 2330 --timeframe D --from 2026-10-01 --to 2026-12-30` |
| **03 現貨帳務與資金** | `.agents/skills/yuanta-spark-suite/scripts/query_accounting.py` | 查詢股票庫存總表（`GetStoreSummary`）、銀行餘額（`GetBankBalance`）、近三日交割款（`GetStkTransactionOutlay`）、未實現／已實現損益、預繳款項與股票圈存（唯讀） | `scripts\query_accounting.py --only summary` |
| **04 當日委成回報（唯讀）** | `.agents/skills/yuanta-spark-suite/scripts/query_reports.py` | 唯讀查詢當日即時回報彙總（`GetRealReportMerge`）、逐筆明細（`GetRealReport`）與委託成交綜合回報（`GetOrderTradeReport`） | `scripts\query_reports.py --mode merge` |
| **05 條件單策略紀錄（唯讀）** | `.agents/skills/yuanta-spark-suite/scripts/query_conditions.py` | 唯讀查詢現行有效條件單（`GetConditionStrategy`）與歷史條件單紀錄（`GetHisConditionStrategy`），附強制唯讀安全聲明 | `scripts\query_conditions.py --mode all --strategy-type 6` |
| **06 期貨報價探測與帳務** | `.agents/skills/yuanta-spark-suite/scripts/query_futures.py` | 以 `GetWatchListAll` + `TAIFEX` 探測期貨即時報價（`TXF1` / `TXFPM1`），並支援期貨庫存與權益數唯讀查詢（未開通期貨時優雅回報權限狀態） | `scripts\query_futures.py --mode quote --symbols TXF1 TXFPM1` |

## 安全紅線（移轉與使用前請務必查閱）
- 本專案全面停用所有真實與模擬下單、興櫃下單、改價／改量／刪單、複式單組合拆解、條件單建立與刪除、預繳款項申請及股票圈存申請功能（嚴禁呼叫 `SendStockOrder`、`SendEmgStockOrder`、`SendFutureOrder`、`SendFutureCombined`、`SendFutureApart`、`SendAlgoCOOdrStrategy`、`DeleteAlgoCOOdrStrategy`、`SendPrefundedMargin`、`SendStockEarmark`），僅允許唯讀查詢與離線測試。
- 詳細禁止規範請查閱：[no-real-orders.md](file:///D:/Project/61230Yuanta/.agents/rules/no-real-orders.md)；若將 `yuanta-spark-suite` 移轉至其他電腦或新專案，請一併複製此規則檔至目標專案的 `.agents/rules/no-real-orders.md`。
- 完整安裝（含 `.NET 8.0` 與 `YUANTA_SDK_DIR` 指向 `YuantaSparkAPI_win-x64_Python/`）、跨機移轉步驟與參數說明，請參閱 [yuanta-spark-suite/README.md](file:///D:/Project/61230Yuanta/.agents/skills/yuanta-spark-suite/README.md)。

## 重要目錄提醒（請勿刪除 `YuantaSparkAPI_win-x64_Python`）
- **不可以刪除 `YuantaSparkAPI_win-x64_Python/` 目錄**。
- 為了保持可攜式 Skill 輕量、不將約 67MB 的官方二進位元件塞進 Skill 或提交至 Git，所有查詢腳本皆在執行時透過 `.env` 的 `YUANTA_SDK_DIR` 動態載入該目錄內的 `YuantaSparkAPI.dll` 及所有相依 `.dll`（例如 `libCGCrypt.dll`、`Grpc.*.dll` 等）。若刪除此目錄，所有查詢腳本都會因找不到 `YuantaSparkAPI.dll` 而無法執行（該目錄已加入 `.gitignore`，不會被提交進版控）。
- 原壓縮檔 `YuantaSparkAPI_win-x64_Python.zip` 解壓後可視需要自行刪除。

## 執行離線單元測試
```powershell
.\.agents\skills\yuanta-spark-suite\.venv\Scripts\python.exe -m pytest tests\test_yuanta_spark_suite_skill.py -v
```
