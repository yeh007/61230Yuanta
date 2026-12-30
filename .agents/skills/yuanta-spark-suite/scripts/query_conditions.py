"""05 / 現行有效與歷史條件單策略查詢（嚴格唯讀）。"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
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
    safe_float,
    safe_int,
)

READONLY_NOTICE = (
    "提示：本工具僅提供條件單唯讀查詢；基於安全規則，已全面停用所有條件單建立與刪除功能"
    "（詳見 references/05-conditions.md）。"
)

STRATEGY_TYPE_LABELS = {
    1: "停損利",
    2: "移動鎖利",
    3: "二擇一",
    4: "母子單",
    5: "多條件",
    6: "全部",
}


def _parse_strategy_row(row: Any, *, is_history: bool = False) -> dict[str, Any]:
    item: dict[str, Any] = {
        "strategy_no": str(getattr(row, "StrategyNo", "")).strip(),
        "strategy_type": str(getattr(row, "StrategyType", "")).strip(),
        "ord_datetime": format_dotnet_datetime(getattr(row, "OrdDateTime", None)),
        "strategy_status": str(getattr(row, "StrategyStatus", "")).strip(),
        "ord_status": str(getattr(row, "OrdStatus", "")).strip(),
        "market": str(getattr(row, "MarketType", "")).strip(),
        "symbol": str(getattr(row, "StkCode", "")).strip(),
        "condition": str(getattr(row, "Condition", "")).strip(),
        "order_kind": str(getattr(row, "OrderKind", "")).strip(),
        "price": str(getattr(row, "Price", "")).strip(),
        "order_qty": safe_int(getattr(row, "OrderQty", 0)),
        "deal_qty": safe_int(getattr(row, "DealQty", 0)),
        "rest_qty": safe_int(getattr(row, "RestQty", 0)),
        "start_date": str(getattr(row, "SDate", "")).strip(),
        "end_date": str(getattr(row, "EDate", "")).strip(),
        "order_type_msg": str(getattr(row, "OrderTypeMsg", "")).strip(),
        "high_px": safe_float(getattr(row, "HighPx", 0.0)),
        "trigger_px": str(getattr(row, "TriggerPx", "")).strip(),
    }
    if is_history:
        # Official Yuanta SDK spells TerminateDate as TermiateDate (missing 'n').
        term = getattr(row, "TermiateDate", None)
        if term is None:
            term = getattr(row, "TerminateDate", "")
        item["terminate_date"] = str(term or "").strip()
        item["cancel_date"] = str(getattr(row, "CancelDate", "") or "").strip()
    return item


def fetch_active_conditions(
    session: SparkSession,
    *,
    strategy_type: int = 6,
    symbol: str = "",
) -> list[dict[str, Any]]:
    sym_arg = symbol.strip().upper() if symbol.strip() else " "
    res = session.request(
        "GetConditionStrategy",
        lambda trader: trader.GetConditionStrategy(session.account, int(strategy_type), sym_arg),
    )
    return [_parse_strategy_row(r, is_history=False) for r in iter_dotnet_list(getattr(res, "ConditionStrategyList", None))]


def fetch_history_conditions(
    session: SparkSession,
    *,
    strategy_type: int = 6,
    symbol: str = "",
    start_date: str,
    end_date: str,
) -> list[dict[str, Any]]:
    s_norm = normalize_date(start_date)
    e_norm = normalize_date(end_date)
    sym_arg = symbol.strip().upper() if symbol.strip() else " "
    res = session.request(
        "GetHisConditionStrategy",
        lambda trader: trader.GetHisConditionStrategy(
            session.account, int(strategy_type), sym_arg, s_norm, e_norm
        ),
    )
    return [_parse_strategy_row(r, is_history=True) for r in iter_dotnet_list(getattr(res, "HisConditionStrategyList", None))]


def render_conditions_markdown(
    *,
    active: list[dict[str, Any]] | None = None,
    history: list[dict[str, Any]] | None = None,
) -> str:
    sections: list[str] = []
    if active is not None:
        if active:
            headers = ["策略單號", "代號", "類型", "狀態", "條件設定", "買賣/價格", "委託/成交量", "效期"]
            rows = [
                [
                    r["strategy_no"],
                    r["symbol"],
                    r["order_type_msg"] or r["strategy_type"],
                    r["ord_status"] or r["strategy_status"],
                    r["condition"],
                    f"{r['order_kind']} @ {r['price']}",
                    f"{r['order_qty']:,}/{r['deal_qty']:,}",
                    f"{r['start_date']}~{r['end_date']}",
                ]
                for r in active
            ]
            sections.append("### 現行有效條件單（GetConditionStrategy）\n\n" + format_markdown_table(headers, rows))
        else:
            sections.append("### 現行有效條件單（GetConditionStrategy）\n\n目前無有效條件單。")

    if history is not None:
        if history:
            headers = ["策略單號", "代號", "類型", "狀態", "條件設定", "委託/成交量", "終止日", "取消日"]
            rows = [
                [
                    r["strategy_no"],
                    r["symbol"],
                    r["order_type_msg"] or r["strategy_type"],
                    r["ord_status"] or r["strategy_status"],
                    r["condition"],
                    f"{r['order_qty']:,}/{r['deal_qty']:,}",
                    r.get("terminate_date", "") or "-",
                    r.get("cancel_date", "") or "-",
                ]
                for r in history
            ]
            sections.append("### 歷史條件單紀錄（GetHisConditionStrategy）\n\n" + format_markdown_table(headers, rows))
        else:
            sections.append("### 歷史條件單紀錄（GetHisConditionStrategy）\n\n查詢區間內無歷史條件單紀錄。")

    sections.append(f"> {READONLY_NOTICE}")
    return "\n\n".join(sections)


def build_parser() -> argparse.ArgumentParser:
    today = date.today()
    default_start = (today - timedelta(days=30)).strftime("%Y-%m-%d")
    default_end = today.strftime("%Y-%m-%d")
    p = argparse.ArgumentParser(description="Yuanta SPARK read-only condition strategy query.")
    p.add_argument("--mode", choices=("all", "active", "history"), default="all", help="Query mode (default: all).")
    p.add_argument(
        "--strategy-type",
        type=int,
        choices=(1, 2, 3, 4, 5, 6),
        default=6,
        help="1:停損利 2:移動鎖利 3:二擇一 4:母子單 5:多條件 6:全部 (default: 6).",
    )
    p.add_argument("--symbol", default="", help="Optional stock symbol filter (empty = all).")
    p.add_argument("--from", dest="start_date", default=default_start, help="History start date (YYYY-MM-DD).")
    p.add_argument("--to", dest="end_date", default=default_end, help="History end date (YYYY-MM-DD).")
    p.add_argument("--json", action="store_true", dest="as_json", help="Output structured JSON.")
    p.add_argument("--env-file", default=None, help="Optional explicit path to .env file.")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    cfg = load_config(args.env_file)
    active: list[dict[str, Any]] | None = None
    history: list[dict[str, Any]] | None = None

    with SparkSession(cfg) as sess:
        if args.mode in ("all", "active"):
            active = fetch_active_conditions(sess, strategy_type=args.strategy_type, symbol=args.symbol)
        if args.mode in ("all", "history"):
            history = fetch_history_conditions(
                sess,
                strategy_type=args.strategy_type,
                symbol=args.symbol,
                start_date=args.start_date,
                end_date=args.end_date,
            )

    if args.as_json:
        print(
            json.dumps(
                {
                    "mode": args.mode,
                    "strategy_type": args.strategy_type,
                    "active": active,
                    "history": history,
                    "notice": READONLY_NOTICE,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print(render_conditions_markdown(active=active, history=history))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
