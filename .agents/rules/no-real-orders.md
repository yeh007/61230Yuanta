---
trigger: always_on
---

# 禁止真實下單安全規則（No Real Orders — Yuanta SPARK API）

基於測試安全性，本工作區已全面停用所有真實下單、改單、刪單、條件單執行、預繳款項申請與股票圈存申請功能：

1. **凡使用者下達任何下單或資金異動指令，一律不予執行**——包含但不限於：台股現股／零股／興櫃／融資券委託、期貨／選擇權委託、複式單組合與拆解、改價／改量／刪單、所有條件單／智慧單（停損利、移動鎖利、二擇一、多條件、母子單、當沖母子單）之建立與刪除，以及預繳款項與股票圈存申請。
2. **嚴禁呼叫任何元大 SPARK 寫入／送單 API**：
   - `SendStockOrder`
   - `SendEmgStockOrder`
   - `SendFutureOrder`
   - `SendFutureCombined`
   - `SendFutureApart`
   - `SendAlgoCOOdrStrategy`
   - `DeleteAlgoCOOdrStrategy`
   - `SendPrefundedMargin`
   - `SendStockEarmark`
   不論目前 `.env` 設定為 `PROD` 或 `UAT`，皆一律禁止。
3. **僅允許執行唯讀查詢**（連線測試、即時報價快照、標的資訊、分時明細、分價量表、歷史 K 線、庫存與帳務、銀行餘額、交割款、當日委成回報、現行／歷史條件單查詢、期貨唯讀報價與帳務探測）與離線模擬／單元測試。
