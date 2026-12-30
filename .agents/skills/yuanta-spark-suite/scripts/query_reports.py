"""04 / 當日即時回報、彙總回報與委託成交綜合回報查詢（唯讀）。"""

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
    format_dotnet_datetime,
    format_markdown_table,
    format_yuanta_date,
    format_yuanta_time,
    iter_dotnet_list,
    load_config,
    safe_float,
    safe_int,
)


def fetch_real_report_merge(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request("GetRealReportMerge", lambda trader: trader.GetRealReportMerge(session.account))
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "RealReportMergeList", None)):
        items.append(
            {
                "order_no": str(getattr(row, "OrderNo", "")).strip(),
                "date": format_yuanta_date(getattr(row, "OrderDate", None)),
                "time": format_yuanta_time(getattr(row, "OrderTime", None)),
                "symbol": str(getattr(row, "CompanyNo", "")).strip(),
                "name": str(getattr(row, "StkCName", "")).strip(),
                "bs": str(getattr(row, "BS", "")).strip(),
                "price": safe_float(getattr(row, "Price", 0.0)),
                "avg_deal_price": safe_float(getattr(row, "AvgDealPrice", 0.0)),
                "order_qty": safe_int(getattr(row, "OrderQty", 0)),
                "ok_qty": safe_int(getattr(row, "OkQty", 0)),
                "status": str(getattr(row, "OrderStatus", "")).strip(),
                "error_no": str(getattr(row, "OrderErrorNo", "")).strip(),
            }
        )
    return items


def fetch_real_report_detail(session: SparkSession) -> list[dict[str, Any]]:
    res = session.request("GetRealReport", lambda trader: trader.GetRealReport(session.account))
    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "RealReportList", None)):
        items.append(
            {
                "order_no": str(getattr(row, "OrderNo", "")).strip(),
                "date": format_yuanta_date(getattr(row, "OrderDate", None)),
                "time": format_yuanta_time(getattr(row, "OrderTime", None)),
                "symbol": str(getattr(row, "CompanyNo", "")).strip(),
                "name": str(getattr(row, "StkCName", "")).strip(),
                "bs": str(getattr(row, "BS", "")).strip(),
                "price": safe_float(getattr(row, "Price", 0.0)),
                "order_qty": safe_int(getattr(row, "OrderQty", 0)),
                "status": str(getattr(row, "OrderStatus", "")).strip(),
                "error_no": str(getattr(row, "OrderErrorNo", "")).strip(),
            }
        )
    return items


def fetch_order_trade_report(session: SparkSession, *, only_trade: bool = False) -> dict[str, list[dict[str, Any]]]:
    res = session.request(
        "GetOrderTradeReport",
        lambda trader: trader.GetOrderTradeReport(bool(only_trade), session.account),
    )
    orders: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StkOrderList", None)):
        orders.append(
            {
                "order_no": str(getattr(row, "OrderNo", "")).strip(),
                "accept_time": f"{format_yuanta_date(getattr(row, 'AcceptDate', None))} {format_yuanta_time(getattr(row, 'AcceptTime', None))}".strip(),
                "market": str(getattr(row, "MarketName", "")).strip(),
                "symbol": str(getattr(row, "CompanyNo", "")).strip(),
                "name": str(getattr(row, "StkName", "")).strip(),
                "bs": str(getattr(row, "BS", "")).strip(),
                "price": safe_float(getattr(row, "Price", 0.0)),
                "order_qty": safe_int(getattr(row, "AfterQty", 0)),
                "ok_qty": safe_int(getattr(row, "OkQty", 0)),
                "status": str(getattr(row, "OrderStatus", "")).strip(),
                "error_msg": str(getattr(row, "ErrorMessage", "")).strip(),
            }
        )

    trades: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "StkTradeList", None)):
        trades.append(
            {
                "order_no": str(getattr(row, "OrderNo", "")).strip(),
                "time": format_dotnet_datetime(getattr(row, "DateTime", None)),
                "market": str(getattr(row, "MarketName", "")).strip(),
                "symbol": str(getattr(row, "CompanyNo", "")).strip(),
                "name": str(getattr(row, "StkName", "")).strip(),
                "bs": str(getattr(row, "BS", "")).strip(),
                "ok_qty": safe_int(getattr(row, "OkQty", 0)),
                "deal_price": safe_float(getattr(row, "SPrice", 0.0)),
            }
        )
    return {"orders": orders, "trades": trades}


def render_merge_markdown(items: list[dict[str, Any]]) -> str:
    if not items:
        return "### 即時回報彙總（GetRealReportMerge）\n\n當日無委託／成交回報。"
    headers = ["委託書號", "時間", "代號", "名稱", "買賣", "委託價", "成交均價", "委託量", "成交量", "狀態"]
    rows = [
        [
            it["order_no"],
            f"{it['date']} {it['time']}".strip(),
            it["symbol"],
            it["name"],
            it["bs"],
            f"{it['price']:.2f}",
            f"{it['avg_deal_price']:.2f}",
            f"{it['order_qty']:,}",
            f"{it['ok_qty']:,}",
            it["status"],
        ]
        for it in items
    ]
    return "### 即時回報彙總（GetRealReportMerge）\n\n" + format_markdown_table(headers, rows)


def render_detail_markdown(items: list[dict[str, Any]]) -> str:
    if not items:
        return "### 即時回報明細（GetRealReport）\n\n當日無即時回報。"
    headers = ["委託書號", "時間", "代號", "名稱", "買賣", "價格", "數量", "狀態", "錯誤碼"]
    rows = [
        [
            it["order_no"],
            f"{it['date']} {it['time']}".strip(),
            it["symbol"],
            it["name"],
            it["bs"],
            f"{it['price']:.2f}",
            f"{it['order_qty']:,}",
            it["status"],
            it["error_no"] or "-",
        ]
        for it in items
    ]
    return "### 即時回報明細（GetRealReport）\n\n" + format_markdown_table(headers, rows)


def render_trade_report_markdown(data: dict[str, list[dict[str, Any]]]) -> str:
    orders = data["orders"]
    trades = data["trades"]
    parts = ["### 現貨委託回報（GetOrderTradeReport）"]
    if orders:
        parts.append(
            format_markdown_table(
                ["委託書號", "時間", "代號", "名稱", "買賣", "委託價", "委託量", "成交量", "狀態", "訊息"],
                [
                    [
                        o["order_no"],
                        o["accept_time"],
                        o["symbol"],
                        o["name"],
                        o["bs"],
                        f"{o['price']:.2f}",
                        f"{o['order_qty']:,}",
                        f"{o['ok_qty']:,}",
                        o["status"],
                        o["error_msg"] or "-",
                    ]
                    for o in orders
                ],
            )
        )
    else:
        parts.append("當日無現貨委託紀錄。")

    parts.append("### 現貨成交回報")
    if trades:
        parts.append(
            format_markdown_table(
                ["委託書號", "成交時間", "代號", "名稱", "買賣", "成交量", "成交價"],
                [
                    [
                        t["order_no"],
                        t["time"],
                        t["symbol"],
                        t["name"],
                        t["bs"],
                        f"{t['ok_qty']:,}",
                        f"{t['deal_price']:.2f}",
                    ]
                    for t in trades
                ],
            )
        )
    else:
        parts.append("當日無現貨成交紀錄。")
    return "\n\n".join(parts)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only order/trade report query.")
    p.add_argument(
        "--mode",
        choices=("merge", "detail", "trade"),
        default="merge",
        help="Report mode: merge (GetRealReportMerge), detail (GetRealReport), trade (GetOrderTradeReport).",
    )
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.env_file)
    with SparkSession(cfg) as sess:
        if args.mode == "merge":
            data: Any = fetch_real_report_merge(sess)
            md = render_merge_markdown(data)
        elif args.mode == "detail":
            data = fetch_real_report_detail(sess)
            md = render_detail_markdown(data)
        else:
            data = fetch_order_trade_report(sess)
            md = render_trade_report_markdown(data)
    if args.as_json:
        print(json.dumps({"mode": args.mode, "data": data}, ensure_ascii=False, indent=2))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
