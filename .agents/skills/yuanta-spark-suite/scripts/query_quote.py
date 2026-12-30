"""01 / 即時報價快照、標的資訊、當日分時明細與分價量表查詢（唯讀）。"""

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
    SparkSession,
    format_markdown_table,
    format_yuanta_time,
    iter_dotnet_list,
    load_config,
    resolve_market_enum,
    safe_float,
    safe_int,
)

MAX_SNAPSHOT_SYMBOLS = 600


def fetch_quote_snapshot(
    session: SparkSession,
    symbols: list[str],
    *,
    market: str = "TWSE",
) -> list[dict[str, Any]]:
    cleaned = [s.strip().upper() for s in symbols if s.strip()]
    if not cleaned:
        raise ValueError("At least one symbol is required.")
    if len(cleaned) > MAX_SNAPSHOT_SYMBOLS:
        raise ValueError(
            f"GetWatchListAll allows at most {MAX_SNAPSHOT_SYMBOLS} symbols per request (got {len(cleaned)})."
        )

    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, market)
    quote_list = sdk.List[sdk.Quote]()
    for sym in cleaned:
        q = sdk.Quote()
        q.MarketType = market_enum
        q.StockCode = sym
        quote_list.Add(q)

    res = session.request(
        "GetWatchListAll",
        lambda trader: trader.GetWatchListAll(session.account, quote_list),
    )

    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "QueryWatchList", None)):
        yst = safe_float(getattr(row, "YstPrice", 0.0))
        deal = safe_float(getattr(row, "DealPrice", 0.0))
        change = round(deal - yst, 4) if (yst > 0 and deal > 0) else 0.0
        change_pct = round((change / yst) * 100.0, 2) if (yst > 0 and deal > 0) else 0.0
        items.append(
            {
                "market": str(getattr(row, "MarketNo", market)),
                "symbol": str(getattr(row, "StkCode", "")).strip(),
                "name": str(getattr(row, "StkName", "")).strip(),
                "deal_price": deal,
                "change": change,
                "change_pct": change_pct,
                "open_price": safe_float(getattr(row, "OpenPrice", 0.0)),
                "high_price": safe_float(getattr(row, "HighPrice", 0.0)),
                "low_price": safe_float(getattr(row, "LowPrice", 0.0)),
                "yst_price": yst,
                "buy_price": safe_float(getattr(row, "BuyPrice", 0.0)),
                "sell_price": safe_float(getattr(row, "SellPrice", 0.0)),
                "total_vol": safe_int(getattr(row, "TotalVol", 0)),
                "total_amt": safe_int(getattr(row, "TotalDealAmt", 0)),
                "up_stop": safe_float(getattr(row, "UpStopPrice", 0.0)),
                "down_stop": safe_float(getattr(row, "DownStopPrice", 0.0)),
                "time": format_yuanta_time(getattr(row, "Time", None)),
            }
        )
    return items


def fetch_stock_info(
    session: SparkSession,
    symbols: list[str],
    *,
    market: str = "TWSE",
) -> list[dict[str, Any]]:
    cleaned = [s.strip().upper() for s in symbols if s.strip()]
    if not cleaned:
        raise ValueError("At least one symbol is required.")
    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, market)
    info_list = sdk.List[sdk.StkInfo]()
    for sym in cleaned:
        info = sdk.StkInfo()
        info.MarketType = market_enum
        info.StockCode = sym
        info_list.Add(info)

    res = session.request(
        "GetStockInformation",
        lambda trader: trader.GetStockInformation(session.account, info_list),
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StockInformationList", None)):
        warnings = [str(w) for w in iter_dotnet_list(getattr(row, "StockWarning", None))]
        items.append(
            {
                "market": str(getattr(row, "MarketNo", market)),
                "symbol": str(getattr(row, "StockCode", "")).strip(),
                "day_trade_mark": str(getattr(row, "Dayoffmark", "")).strip(),
                "credit_percent": safe_int(getattr(row, "Creditpercent", 0)),
                "lend_percent": safe_int(getattr(row, "Lendpercent", 0)),
                "credit_remnants": safe_int(getattr(row, "Creditremnants", 0)),
                "lend_remnants": safe_int(getattr(row, "Lendremnants", 0)),
                "lend_sell_mark": str(getattr(row, "LendSellMark", "")).strip(),
                "recall_date": str(getattr(row, "RecallDate", "")).strip(),
                "lend_qty": safe_int(getattr(row, "LendQty", 0)),
                "warnings": warnings,
                "update_date": str(getattr(row, "UpdateDate", "")).strip(),
            }
        )
    return items


def fetch_tick_detail(
    session: SparkSession,
    symbol: str,
    *,
    market: str = "TWSE",
    tick_type: int = 1,
) -> list[dict[str, Any]]:
    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, market)
    sel_enum = sdk.enumStkTickSelectType(int(tick_type))
    res = session.request(
        "GetStkTickDetail",
        lambda trader: trader.GetStkTickDetail(session.account, market_enum, symbol.strip().upper(), sel_enum),
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StickDetailList", None)):
        items.append(
            {
                "timestamp": str(getattr(row, "TimeStamp", "")),
                "deal_price": safe_float(getattr(row, "DealPrice", 0.0)),
                "deal_vol": safe_int(getattr(row, "DealVol", 0)),
                "buy_price": safe_float(getattr(row, "BuyPrice", 0.0)),
                "sell_price": safe_float(getattr(row, "SellPrice", 0.0)),
                "seq_no": safe_int(getattr(row, "SeqNo", 0)),
                "in_out_flag": safe_int(getattr(row, "InOutFlag", 0)),
            }
        )
    return items


def fetch_classify_price(
    session: SparkSession,
    symbol: str,
    *,
    market: str = "TWSE",
) -> list[dict[str, Any]]:
    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, market)
    res = session.request(
        "GetStkClassifyPrice",
        lambda trader: trader.GetStkClassifyPrice(session.account, market_enum, symbol.strip().upper()),
    )
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "ClassifyPriceList", None)):
        items.append(
            {
                "price": safe_float(getattr(row, "Price", 0.0)),
                "in_vol": safe_int(getattr(row, "InDealVol", 0)),
                "out_vol": safe_int(getattr(row, "OutDealVol", 0)),
                "total_vol": safe_int(getattr(row, "TotalDealVol", 0)),
            }
        )
    return items


def render_snapshot_markdown(items: list[dict[str, Any]]) -> str:
    if not items:
        return "查無報價資料。"
    headers = ["市場", "代號", "名稱", "成交價", "漲跌", "漲跌幅%", "開/高/低", "昨收", "買/賣價", "總量", "時間"]
    rows = [
        [
            it["market"],
            it["symbol"],
            it["name"],
            f"{it['deal_price']:.2f}",
            f"{it['change']:+.2f}",
            f"{it['change_pct']:+.2f}%",
            f"{it['open_price']:.2f}/{it['high_price']:.2f}/{it['low_price']:.2f}",
            f"{it['yst_price']:.2f}",
            f"{it['buy_price']:.2f}/{it['sell_price']:.2f}",
            f"{it['total_vol']:,}",
            it["time"],
        ]
        for it in items
    ]
    return "### 即時報價快照（GetWatchListAll）\n\n" + format_markdown_table(headers, rows)


def render_info_markdown(items: list[dict[str, Any]]) -> str:
    if not items:
        return "查無標的資訊。"
    headers = ["市場", "代號", "當沖註記", "融資成數", "融券成數", "融資餘額", "融券餘額", "警示", "更新日"]
    rows = [
        [
            it["market"],
            it["symbol"],
            it["day_trade_mark"],
            it["credit_percent"],
            it["lend_percent"],
            f"{it['credit_remnants']:,}",
            f"{it['lend_remnants']:,}",
            ",".join(it["warnings"]) or "-",
            it["update_date"],
        ]
        for it in items
    ]
    return "### 標的資訊查詢（GetStockInformation）\n\n" + format_markdown_table(headers, rows)


def render_ticks_markdown(symbol: str, items: list[dict[str, Any]], limit: int) -> str:
    if not items:
        return f"{symbol} 查無當日分時明細。"
    subset = items[-limit:] if limit > 0 else items
    headers = ["序號", "時間", "成交價", "單量", "買價", "賣價", "內外盤"]
    rows = [
        [
            it["seq_no"],
            it["timestamp"],
            f"{it['deal_price']:.2f}",
            f"{it['deal_vol']:,}",
            f"{it['buy_price']:.2f}",
            f"{it['sell_price']:.2f}",
            it["in_out_flag"],
        ]
        for it in subset
    ]
    return (
        f"### {symbol} 當日分時明細（顯示最新 {len(subset)} / 共 {len(items)} 筆）\n\n"
        + format_markdown_table(headers, rows)
    )


def render_classify_markdown(symbol: str, items: list[dict[str, Any]], limit: int) -> str:
    if not items:
        return f"{symbol} 查無分價量表資料。"
    subset = sorted(items, key=lambda x: x["price"], reverse=True)
    if limit > 0:
        subset = subset[:limit]
    headers = ["價位", "內盤量", "外盤量", "總成交量"]
    rows = [
        [f"{it['price']:.2f}", f"{it['in_vol']:,}", f"{it['out_vol']:,}", f"{it['total_vol']:,}"]
        for it in subset
    ]
    return f"### {symbol} 分價量表（GetStkClassifyPrice）\n\n" + format_markdown_table(headers, rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only quote / stock info / tick / classify query.")
    p.add_argument("symbols", nargs="+", help="One or more stock/futures symbols (e.g. 2330 2885).")
    p.add_argument(
        "--mode",
        choices=("snapshot", "info", "ticks", "classify"),
        default="snapshot",
        help="Query mode (default: snapshot).",
    )
    p.add_argument(
        "--market",
        choices=("TWSE", "TWOTC", "TAIFEX", "TWEMERGING", "TWSEODD", "TWOTCODD"),
        default="TWSE",
        help="Market type (default: TWSE).",
    )
    p.add_argument("--tick-type", type=int, default=1, help="Tick select type for --mode ticks (default: 1).")
    p.add_argument("--limit", type=int, default=30, help="Max rows displayed in Markdown for ticks/classify.")
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cleaned_symbols = [s.strip().upper() for s in args.symbols if s.strip()]
    if not cleaned_symbols:
        raise ValueError("At least one symbol is required.")
    if args.mode == "snapshot" and len(cleaned_symbols) > MAX_SNAPSHOT_SYMBOLS:
        raise ValueError(
            f"GetWatchListAll allows at most {MAX_SNAPSHOT_SYMBOLS} symbols per request (got {len(cleaned_symbols)})."
        )
    cfg = load_config(args.env_file)
    with SparkSession(cfg) as sess:
        if args.mode == "snapshot":
            data = fetch_quote_snapshot(sess, args.symbols, market=args.market)
            output = json.dumps({"mode": args.mode, "market": args.market, "items": data}, ensure_ascii=False, indent=2) if args.as_json else render_snapshot_markdown(data)
        elif args.mode == "info":
            data = fetch_stock_info(sess, args.symbols, market=args.market)
            output = json.dumps({"mode": args.mode, "market": args.market, "items": data}, ensure_ascii=False, indent=2) if args.as_json else render_info_markdown(data)
        elif args.mode == "ticks":
            sym = args.symbols[0]
            data = fetch_tick_detail(sess, sym, market=args.market, tick_type=args.tick_type)
            output = json.dumps({"mode": args.mode, "market": args.market, "symbol": sym, "items": data}, ensure_ascii=False, indent=2) if args.as_json else render_ticks_markdown(sym, data, args.limit)
        else:
            sym = args.symbols[0]
            data = fetch_classify_price(sess, sym, market=args.market)
            output = json.dumps({"mode": args.mode, "market": args.market, "symbol": sym, "items": data}, ensure_ascii=False, indent=2) if args.as_json else render_classify_markdown(sym, data, args.limit)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
