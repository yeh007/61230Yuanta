"""03 / 現貨帳務查詢（庫存總表、未實現/已實現損益、銀行餘額、交割款、預繳、圈存，嚴格唯讀）。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from _client import (
    SparkAPIError,
    SparkSession,
    format_markdown_table,
    iter_dotnet_list,
    load_config,
    normalize_date,
    resolve_market_enum,
    safe_float,
    safe_int,
)

TRADE_KIND_LABELS = {0: "現股", 3: "資買", 4: "券賣", 6: "借券"}


def _extract_unrealized_cost(item: Any) -> float:
    """Extract Cost from .NET UnGainLossDetail item (supports both field reflection and direct attr)."""
    if hasattr(item, "Cost"):
        return safe_float(getattr(item, "Cost"))
    get_type = getattr(item, "GetType", None)
    if callable(get_type):
        try:
            flags = None
            try:
                from System.Reflection import BindingFlags  # type: ignore[import-not-found]

                flags = (
                    BindingFlags.Instance
                    | BindingFlags.Public
                    | BindingFlags.NonPublic
                    | BindingFlags.DeclaredOnly
                )
            except Exception:
                flags = None
            t = get_type()
            field = t.GetField("Cost", flags) if flags is not None else t.GetField("Cost")
            if field is not None:
                return safe_float(field.GetValue(item))
        except Exception:
            pass
    return 0.0


def fetch_inventory(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request("GetStoreSummary", lambda trader: trader.GetStoreSummary(session.account))
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StkStoreList", None)):
        tk = safe_int(getattr(row, "TradeKind", 0))
        items.append(
            {
                "trade_kind": TRADE_KIND_LABELS.get(tk, str(tk)),
                "market": str(getattr(row, "MarketName", getattr(row, "MarketNo", ""))).strip(),
                "symbol": str(getattr(row, "StkCode", "")).strip(),
                "name": str(getattr(row, "StkName", "")).strip(),
                "qty": safe_int(getattr(row, "StockQty", 0)),
                "trading_qty": safe_int(getattr(row, "TradingQty", 0)),
                "avg_price": safe_float(getattr(row, "Price", 0.0)),
                "cost": safe_float(getattr(row, "Cost", 0.0)),
                "market_price": safe_float(getattr(row, "MarketPrice", 0.0)),
                "market_value": safe_float(getattr(row, "MarketAmt", 0.0)),
                "unrealized_pnl": safe_float(getattr(row, "ReturnAmt", 0.0)),
                "currency": str(getattr(row, "CurrencyType", "TWD")).strip(),
            }
        )
    return items


def fetch_bank_balance(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request("GetBankBalance", lambda trader: trader.GetBankBalance(session.account))
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "BankBalanceList", None)):
        items.append(
            {
                "response_time": str(getattr(row, "ResponseTime", "")).strip(),
                "bank_account": str(getattr(row, "BankAccount", "")).strip(),
                "available_balance": safe_float(getattr(row, "AvailableBalance", 0.0)),
                "message": str(getattr(row, "Message", "")).strip(),
            }
        )
    return items


def fetch_outlay(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request(
        "GetStkTransactionOutlay", lambda trader: trader.GetStkTransactionOutlay(session.account)
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "TransactionOutlayList", None)):
        items.append(
            {
                "settlement_day": str(getattr(row, "SettlementDay", "")).strip(),
                "settlement_amt": safe_float(getattr(row, "SettlementAmt", 0.0)),
            }
        )
    return items


def fetch_unrealized(session: SparkSession, symbol: str, market: str = "TWSE") -> list[dict[str, Any]]:
    market_enum = resolve_market_enum(session.sdk, market)
    res = session.request(
        "GetUnrealizedGainLossDetail",
        lambda trader: trader.GetUnrealizedGainLossDetail(session.account, market_enum, symbol.strip().upper()),
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "UnGainLossDetailList", None)):
        tk = safe_int(getattr(row, "TradeKind", 0))
        items.append(
            {
                "trade_date": str(getattr(row, "TradeDate", "")).strip(),
                "trade_kind": TRADE_KIND_LABELS.get(tk, str(tk)),
                "symbol": str(getattr(row, "StkCode", "")).strip(),
                "qty": safe_int(getattr(row, "StockQty", 0)),
                "price": safe_float(getattr(row, "Price", 0.0)),
                "cost": _extract_unrealized_cost(row),
                "market_value": safe_float(getattr(row, "MarketAmt", 0.0)),
                "unrealized_pnl": safe_float(getattr(row, "ReturnAmt", 0.0)),
                "interest": safe_int(getattr(row, "Interest", 0)),
            }
        )
    return items


def fetch_realized(session: SparkSession, start_date: str, end_date: str) -> list[dict[str, Any]]:
    s_norm = normalize_date(start_date)
    e_norm = normalize_date(end_date)
    res = session.request(
        "GetHisRealizedGainLoss",
        lambda trader: trader.GetHisRealizedGainLoss(session.account, s_norm, e_norm),
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "RealizedGainLossList", None)):
        items.append(
            {
                "trade_date": str(getattr(row, "TradeDate", "")).strip(),
                "symbol": str(getattr(row, "StkCode", "")).strip(),
                "trade_kind": str(getattr(row, "TradeKind", "")).strip(),
                "price": safe_float(getattr(row, "Price", 0.0)),
                "qty": safe_int(getattr(row, "Qty", 0)),
                "cost": safe_float(getattr(row, "Cost", 0.0)),
                "total_amt": safe_float(getattr(row, "TotalAMT", 0.0)),
                "charge": safe_float(getattr(row, "Charge", 0.0)),
                "tax": safe_float(getattr(row, "Tax", 0.0)),
                "profit_loss": safe_float(getattr(row, "ProfitLoss", 0.0)),
                "order_no": str(getattr(row, "OrderNo", "")).strip(),
            }
        )
    return items


def fetch_prefunded(session: SparkSession) -> dict[str, Any]:
    res = session.request("GetPrefundedMargin", lambda trader: trader.GetPrefundedMargin(session.account))
    return {
        "account": str(getattr(res, "Account", session.account)).strip(),
        "currency": str(getattr(res, "Currency", "")).strip(),
        "prepayment_amt": safe_float(getattr(res, "PrepaymentAmt", 0.0)),
    }


def fetch_earmark(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request("GetStockEarmark", lambda trader: trader.GetStockEarmark(session.account))
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StockEarmarkList", None)):
        items.append(
            {
                "symbol": str(getattr(row, "StockCode", "")).strip(),
                "able_block_qty": safe_int(getattr(row, "AbleBlockQty", 0)),
                "blocked_qty": safe_int(getattr(row, "BlockedQty", 0)),
            }
        )
    return items


def fetch_accounting_summary(session: SparkSession) -> dict[str, Any]:
    result: dict[str, Any] = {
        "inventory": [],
        "inventory_error": None,
        "bank": [],
        "bank_error": None,
        "outlay": [],
        "outlay_error": None,
    }
    try:
        result["inventory"] = fetch_inventory(session)
    except (SparkAPIError, TimeoutError) as exc:
        result["inventory_error"] = str(exc)

    try:
        result["bank"] = fetch_bank_balance(session)
    except (SparkAPIError, TimeoutError) as exc:
        result["bank_error"] = str(exc)

    try:
        result["outlay"] = fetch_outlay(session)
    except (SparkAPIError, TimeoutError) as exc:
        result["outlay_error"] = str(exc)

    return result


def render_inventory_markdown(items: list[dict[str, Any]], error: str | None = None) -> str:
    if error:
        return f"### 股票庫存總表\n\n查詢失敗：{error}"
    if not items:
        return "### 股票庫存總表\n\n目前無現貨庫存。"
    headers = ["類別", "市場", "代號", "名稱", "股數", "可交易", "均價", "市價", "成本", "市值", "未實現損益"]
    rows = [
        [
            it["trade_kind"],
            it["market"],
            it["symbol"],
            it["name"],
            f"{it['qty']:,}",
            f"{it['trading_qty']:,}",
            f"{it['avg_price']:.2f}",
            f"{it['market_price']:.2f}",
            f"{it['cost']:,.0f}",
            f"{it['market_value']:,.0f}",
            f"{it['unrealized_pnl']:+,.0f}",
        ]
        for it in items
    ]
    return "### 股票庫存總表（GetStoreSummary）\n\n" + format_markdown_table(headers, rows)


def render_bank_markdown(items: list[dict[str, Any]], error: str | None = None) -> str:
    if error:
        return f"### 銀行餘額\n\n查詢失敗：{error}"
    if not items:
        return "### 銀行餘額\n\n查無銀行餘額資料。"
    headers = ["回覆時間", "銀行帳號", "可用餘額", "訊息"]
    rows = [
        [it["response_time"], it["bank_account"], f"{it['available_balance']:,.2f}", it["message"] or "-"]
        for it in items
    ]
    return "### 銀行餘額（GetBankBalance）\n\n" + format_markdown_table(headers, rows)


def render_outlay_markdown(items: list[dict[str, Any]], error: str | None = None) -> str:
    if error:
        return f"### 近三日台幣交割款\n\n查詢失敗：{error}"
    if not items:
        return "### 近三日台幣交割款\n\n查無交割款資料。"
    headers = ["交割日期", "交割金額 (TWD)"]
    rows = [[it["settlement_day"], f"{it['settlement_amt']:+,.0f}"] for it in items]
    return "### 近三日台幣交割款（GetStkTransactionOutlay）\n\n" + format_markdown_table(headers, rows)


def render_summary_markdown(summary: dict[str, Any]) -> str:
    return "\n\n".join(
        [
            render_inventory_markdown(summary["inventory"], summary["inventory_error"]),
            render_bank_markdown(summary["bank"], summary["bank_error"]),
            render_outlay_markdown(summary["outlay"], summary["outlay_error"]),
        ]
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only stock accounting queries.")
    p.add_argument(
        "--only",
        choices=("summary", "inventory", "bank", "outlay", "unrealized", "realized", "prefunded", "earmark"),
        default="summary",
        help="Accounting section to query (default: summary).",
    )
    p.add_argument("--symbol", default="", help="Stock symbol (required for --only unrealized).")
    p.add_argument("--market", choices=("TWSE", "TWOTC"), default="TWSE", help="Market for --only unrealized.")
    p.add_argument("--from", dest="start_date", default="", help="Start date for --only realized.")
    p.add_argument("--to", dest="end_date", default="", help="End date for --only realized.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.only == "unrealized" and not args.symbol.strip():
        raise SystemExit("--symbol is required when --only unrealized")
    if args.only == "realized":
        if not args.start_date or not args.end_date:
            raise SystemExit("--from and --to are required when --only realized")
        normalize_date(args.start_date)
        normalize_date(args.end_date)
    cfg = load_config(args.env_file)

    with SparkSession(cfg) as sess:
        if args.only == "summary":
            data: Any = fetch_accounting_summary(sess)
            md = render_summary_markdown(data)
        elif args.only == "inventory":
            data = fetch_inventory(sess)
            md = render_inventory_markdown(data)
        elif args.only == "bank":
            data = fetch_bank_balance(sess)
            md = render_bank_markdown(data)
        elif args.only == "outlay":
            data = fetch_outlay(sess)
            md = render_outlay_markdown(data)
        elif args.only == "unrealized":
            if not args.symbol:
                raise SystemExit("--symbol is required when --only unrealized")
            data = fetch_unrealized(sess, args.symbol, args.market)
            md = (
                f"### {args.symbol.upper()} 未實現損益明細\n\n"
                + (
                    format_markdown_table(
                        ["成交日", "類別", "股數", "均價", "成本", "市值", "未實現損益"],
                        [
                            [
                                r["trade_date"],
                                r["trade_kind"],
                                f"{r['qty']:,}",
                                f"{r['price']:.2f}",
                                f"{r['cost']:,.0f}",
                                f"{r['market_value']:,.0f}",
                                f"{r['unrealized_pnl']:+,.0f}",
                            ]
                            for r in data
                        ],
                    )
                    if data
                    else "查無未實現損益明細。"
                )
            )
        elif args.only == "realized":
            if not args.start_date or not args.end_date:
                raise SystemExit("--from and --to are required when --only realized")
            data = fetch_realized(sess, args.start_date, args.end_date)
            md = (
                "### 已實現損益查詢（GetHisRealizedGainLoss）\n\n"
                + (
                    format_markdown_table(
                        ["日期", "代號", "股數", "均價", "成本", "總價金", "已實現損益", "委託書號"],
                        [
                            [
                                r["trade_date"],
                                r["symbol"],
                                f"{r['qty']:,}",
                                f"{r['price']:.2f}",
                                f"{r['cost']:,.0f}",
                                f"{r['total_amt']:,.0f}",
                                f"{r['profit_loss']:+,.0f}",
                                r["order_no"],
                            ]
                            for r in data
                        ],
                    )
                    if data
                    else "查無已實現損益紀錄。"
                )
            )
        elif args.only == "prefunded":
            data = fetch_prefunded(sess)
            md = (
                "### 預繳款項查詢（GetPrefundedMargin）\n\n"
                + format_markdown_table(["幣別", "預繳金額"], [[data["currency"], f"{data['prepayment_amt']:,.2f}"]])
            )
        else:
            data = fetch_earmark(sess)
            md = (
                "### 股票圈存查詢（GetStockEarmark）\n\n"
                + (
                    format_markdown_table(
                        ["代號", "可圈存股數", "已圈存股數"],
                        [[r["symbol"], f"{r['able_block_qty']:,}", f"{r['blocked_qty']:,}"] for r in data],
                    )
                    if data
                    else "查無股票圈存紀錄。"
                )
            )

    if args.as_json:
        print(json.dumps({"only": args.only, "data": data}, ensure_ascii=False, indent=2))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
