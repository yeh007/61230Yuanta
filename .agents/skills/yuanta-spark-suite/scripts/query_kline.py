"""02 / 歷史 K 線查詢（GetKLine，唯讀，限台股上市櫃）。"""

from __future__ import annotations

import argparse
from datetime import datetime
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
    iter_dotnet_list,
    load_config,
    normalize_date,
    resolve_market_enum,
    safe_float,
    safe_int,
)

KLINE_TYPE_MAP: dict[str, int] = {
    "1m": 0,
    "5m": 1,
    "15m": 2,
    "30m": 3,
    "60m": 4,
    "D": 11,
    "W": 12,
    "M": 13,
}

# Official single-query max span (days) from GetKLine_IO_Spec.doc.
KLINE_MAX_DAYS: dict[str, int] = {
    "1m": 1,
    "5m": 5,
    "15m": 5,
    "30m": 5,
    "60m": 5,
    "D": 366,
    "W": 1827,
    "M": 3653,
}


def validate_kline_range(timeframe: str, start_date: str, end_date: str) -> tuple[str, str]:
    if timeframe not in KLINE_TYPE_MAP:
        raise ValueError(f"Unsupported timeframe {timeframe!r}; expected one of {tuple(KLINE_TYPE_MAP)}.")
    s_norm = normalize_date(start_date)
    e_norm = normalize_date(end_date)
    s_dt = datetime.strptime(s_norm, "%Y/%m/%d")
    e_dt = datetime.strptime(e_norm, "%Y/%m/%d")
    if s_dt > e_dt:
        raise ValueError(f"Start date ({s_norm}) must be <= end date ({e_norm}).")
    span_days = (e_dt - s_dt).days
    max_days = KLINE_MAX_DAYS[timeframe]
    if span_days > max_days:
        raise ValueError(
            f"Timeframe {timeframe} exceeds Yuanta single-query limit ({max_days} days max; got {span_days} days)."
        )
    return s_norm, e_norm


def fetch_kline(
    session: SparkSession,
    symbol: str,
    market: str,
    timeframe: str,
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    s_norm, e_norm = validate_kline_range(timeframe, start_date, end_date)
    sdk = session.sdk
    market_enum = resolve_market_enum(sdk, market)
    kline_enum = sdk.KLineType(KLINE_TYPE_MAP[timeframe])

    res = session.request(
        "GetKLine",
        lambda trader: trader.GetKLine(
            session.account, kline_enum, market_enum, symbol.strip().upper(), s_norm, e_norm
        ),
    )

    bars: list[dict[str, Any]] = []
    for row in iter_dotnet_list(getattr(res, "KLineList", None)):
        bars.append(
            {
                "timestamp": format_dotnet_datetime(getattr(row, "TimeStamp", None)),
                "open": safe_float(getattr(row, "OpenPrice", 0.0)),
                "high": safe_float(getattr(row, "HighPrice", 0.0)),
                "low": safe_float(getattr(row, "LowPrice", 0.0)),
                "close": safe_float(getattr(row, "ClosePrice", 0.0)),
                "volume": safe_int(getattr(row, "DealVol", 0)),
            }
        )
    return bars


def render_kline_markdown(symbol: str, timeframe: str, bars: list[dict[str, Any]], limit: int = 50) -> str:
    if not bars:
        return f"{symbol} ({timeframe}) 查無 K 線資料。"
    subset = bars[-limit:] if limit > 0 else bars
    headers = ["時間", "開盤", "最高", "最低", "收盤", "成交量"]
    rows = [
        [
            b["timestamp"],
            f"{b['open']:.2f}",
            f"{b['high']:.2f}",
            f"{b['low']:.2f}",
            f"{b['close']:.2f}",
            f"{b['volume']:,}",
        ]
        for b in subset
    ]
    return (
        f"### {symbol} 歷史 K 線（週期 `{timeframe}`，顯示最新 {len(subset)} / 共 {len(bars)} 根）\n\n"
        + format_markdown_table(headers, rows)
    )


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only historical K-line query (GetKLine).")
    p.add_argument("--symbol", required=True, help="TWSE/TWOTC stock symbol (e.g. 2330).")
    p.add_argument("--market", choices=("TWSE", "TWOTC"), default="TWSE", help="Market type (default: TWSE).")
    p.add_argument(
        "--timeframe",
        choices=tuple(KLINE_TYPE_MAP.keys()),
        default="D",
        help="K-line interval (default: D).",
    )
    p.add_argument("--from", dest="start_date", required=True, help="Start date (YYYY-MM-DD or YYYY/MM/DD).")
    p.add_argument("--to", dest="end_date", required=True, help="End date (YYYY-MM-DD or YYYY/MM/DD).")
    p.add_argument("--limit", type=int, default=50, help="Max rows displayed in Markdown (default: 50).")
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    validate_kline_range(args.timeframe, args.start_date, args.end_date)
    cfg = load_config(args.env_file)
    with SparkSession(cfg, throttle_sec=1.0) as sess:
        bars = fetch_kline(sess, args.symbol, args.market, args.timeframe, args.start_date, args.end_date)
    if args.as_json:
        print(
            json.dumps(
                {
                    "symbol": args.symbol.upper(),
                    "market": args.market,
                    "timeframe": args.timeframe,
                    "count": len(bars),
                    "bars": bars,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(render_kline_markdown(args.symbol.upper(), args.timeframe, bars, limit=args.limit))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
