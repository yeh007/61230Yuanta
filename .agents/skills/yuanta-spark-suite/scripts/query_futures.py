"""06 / 期貨報價探測（TAIFEX）與期貨唯讀帳務查詢。"""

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
    format_yuanta_time,
    iter_dotnet_list,
    load_config,
    resolve_market_enum,
    safe_float,
    safe_int,
)

DEFAULT_FUTURES_PROBE_SYMBOLS = ["TXF1", "TXFPM1"]


def probe_futures_quotes(session: SparkSession, symbols: list[str]) -> dict[str, Any]:
    """Probe TAIFEX futures quotes using the current logged-in account (even if securities-only)."""
    cleaned = [s.strip().upper() for s in symbols if s.strip()]
    if not cleaned:
        cleaned = list(DEFAULT_FUTURES_PROBE_SYMBOLS)

    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, "TAIFEX")
    quote_list = sdk.List[sdk.Quote]()
    for sym in cleaned:
        q = sdk.Quote()
        q.MarketType = market_enum
        q.StockCode = sym
        quote_list.Add(q)

    try:
        res = session.request(
            "GetWatchListAll",
            lambda trader: trader.GetWatchListAll(session.account, quote_list),
        )
    except SparkAPIError as exc:
        status = "permission_denied" if exc.dw_index == 5 else "api_error"
        return {
            "status": status,
            "market": "TAIFEX",
            "symbols": cleaned,
            "dw_index": exc.dw_index,
            "message": str(exc),
            "items": [],
        }
    except TimeoutError as exc:
        return {
            "status": "timeout",
            "market": "TAIFEX",
            "symbols": cleaned,
            "dw_index": None,
            "message": str(exc),
            "items": [],
        }

    items: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "QueryWatchList", None)):
        items.append(
            {
                "market": str(getattr(row, "MarketNo", "TAIFEX")),
                "symbol": str(getattr(row, "StkCode", "")).strip(),
                "name": str(getattr(row, "StkName", "")).strip(),
                "deal_price": safe_float(getattr(row, "DealPrice", 0.0)),
                "open_price": safe_float(getattr(row, "OpenPrice", 0.0)),
                "high_price": safe_float(getattr(row, "HighPrice", 0.0)),
                "low_price": safe_float(getattr(row, "LowPrice", 0.0)),
                "yst_price": safe_float(getattr(row, "YstPrice", 0.0)),
                "buy_price": safe_float(getattr(row, "BuyPrice", 0.0)),
                "sell_price": safe_float(getattr(row, "SellPrice", 0.0)),
                "total_vol": safe_int(getattr(row, "TotalVol", 0)),
                "time": format_yuanta_time(getattr(row, "Time", None)),
            }
        )

    return {
        "status": "ok" if items else "empty",
        "market": "TAIFEX",
        "symbols": cleaned,
        "dw_index": None,
        "message": "成功取得 TAIFEX 期貨報價" if items else "伺服器已回應，但查無對應期貨報價資料（可能代碼無效或未開通期貨報價權限）",
        "items": items,
    }


def fetch_futures_account_section(
    session: SparkSession,
    mode: str,
    *,
    currency: str = "TWD",
) -> dict[str, Any]:
    try:
        if mode == "inventory":
            res = session.request("GetFutStoreSummary", lambda t: t.GetFutStoreSummary(session.account))
            rows = [
                {
                    "commodity": str(getattr(r, "Commodity1", "")).strip(),
                    "name": str(getattr(r, "StkName1", "")).strip(),
                    "bs": str(getattr(r, "BS", "")).strip(),
                    "qty": safe_int(getattr(r, "Qty", 0)),
                    "market_price": safe_float(getattr(r, "MarketPrice1", 0.0)),
                    "currency": str(getattr(r, "CurrencyType", "")).strip(),
                }
                for r in iter_dotnet_list(getattr(res, "FutStoreList", None))
            ]
            return {"status": "ok", "mode": mode, "items": rows}

        if mode == "ov-inventory":
            res = session.request("GetOVFutStoreSummary", lambda t: t.GetOVFutStoreSummary(session.account))
            rows = [
                {
                    "commodity": str(getattr(r, "Commodity1", "")).strip(),
                    "name": str(getattr(r, "StkName1", "")).strip(),
                    "bs": str(getattr(r, "BS", "")).strip(),
                    "qty": safe_int(getattr(r, "Qty", 0)),
                    "market_price": safe_float(getattr(r, "MarketPrice1", 0.0)),
                    "currency": str(getattr(r, "CurrencyType", "")).strip(),
                }
                for r in iter_dotnet_list(getattr(res, "OVFutStoreList", None))
            ]
            return {"status": "ok", "mode": mode, "items": rows}

        if mode == "equity":
            res = session.request(
                "GetFutInterestStore", lambda t: t.GetFutInterestStore(session.account, "1", currency)
            )
            return {
                "status": "ok",
                "mode": mode,
                "items": [
                    {
                        "currency": str(getattr(res, "Currency", currency)),
                        "equity": safe_float(getattr(res, "Equity", 0.0)),
                        "canuse_margin": safe_float(getattr(res, "CanuseMargin", 0.0)),
                        "all_im": safe_float(getattr(res, "AllIm", 0.0)),
                        "risk_rate": str(getattr(res, "RiskRate", "")),
                        "advisory": str(getattr(res, "Advisory", "")),
                    }
                ],
            }

        res = session.request("GetFutSprStore", lambda t: t.GetFutSprStore(session.account))
        rows = [
            {
                "commodity": str(getattr(r, "CommodityID", "")).strip(),
                "name": str(getattr(r, "StkName", "")).strip(),
                "bs": str(getattr(r, "BS", "")).strip(),
                "qty": safe_int(getattr(r, "Qty", 0)),
                "match_price": safe_float(getattr(r, "MatchPrice", 0.0)),
            }
            for r in iter_dotnet_list(getattr(res, "FutSprStoreList", None))
        ]
        return {"status": "ok", "mode": mode, "items": rows}

    except SparkAPIError as exc:
        return {
            "status": "permission_denied" if exc.dw_index == 5 else "api_error",
            "mode": mode,
            "dw_index": exc.dw_index,
            "message": str(exc),
            "items": [],
        }
    except TimeoutError as exc:
        return {"status": "timeout", "mode": mode, "dw_index": None, "message": str(exc), "items": []}


def render_futures_probe_markdown(probe: dict[str, Any]) -> str:
    status = probe["status"]
    if status == "ok":
        headers = ["市場", "代號", "名稱", "成交價", "開/高/低", "昨收", "買/賣價", "總量", "時間"]
        rows = [
            [
                it["market"],
                it["symbol"],
                it["name"],
                f"{it['deal_price']:.2f}",
                f"{it['open_price']:.2f}/{it['high_price']:.2f}/{it['low_price']:.2f}",
                f"{it['yst_price']:.2f}",
                f"{it['buy_price']:.2f}/{it['sell_price']:.2f}",
                f"{it['total_vol']:,}",
                it["time"],
            ]
            for it in probe["items"]
        ]
        return "### 期貨報價探測（TAIFEX — 可查價）\n\n" + format_markdown_table(headers, rows)
    if status == "permission_denied":
        return (
            "### 期貨報價探測（TAIFEX — 權限不足）\n\n"
            f"- 狀態：`permission_denied`（`dwIndex={probe['dw_index']}`）\n"
            f"- 伺服器訊息：{probe['message']}\n"
            "- 結論：目前登入的帳號未具備期貨（TAIFEX）報價查詢權限。"
        )
    return (
        f"### 期貨報價探測（TAIFEX — {status}）\n\n"
        f"- 查詢代號：{', '.join(probe['symbols'])}\n"
        f"- 訊息：{probe['message']}"
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only TAIFEX quote probe & futures accounting.")
    p.add_argument(
        "--mode",
        choices=("quote", "inventory", "ov-inventory", "equity", "spread"),
        default="quote",
        help="Query mode (default: quote).",
    )
    p.add_argument(
        "--symbols",
        nargs="+",
        default=DEFAULT_FUTURES_PROBE_SYMBOLS,
        help="TAIFEX symbols for --mode quote (default: TXF1 TXFPM1).",
    )
    p.add_argument("--currency", default="TWD", help="Currency for --mode equity (default: TWD).")
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.env_file)
    with SparkSession(cfg) as sess:
        if args.mode == "quote":
            data = probe_futures_quotes(sess, args.symbols)
            md = render_futures_probe_markdown(data)
        else:
            data = fetch_futures_account_section(sess, args.mode, currency=args.currency)
            if data["status"] != "ok":
                md = f"### 期貨帳務查詢（{args.mode} — {data['status']}）\n\n- 訊息：{data.get('message', '')}"
            elif not data["items"]:
                md = f"### 期貨帳務查詢（{args.mode}）\n\n查無資料。"
            else:
                headers = list(data["items"][0].keys())
                rows = [[row[h] for h in headers] for row in data["items"]]
                md = f"### 期貨帳務查詢（{args.mode}）\n\n" + format_markdown_table(headers, rows)

    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
