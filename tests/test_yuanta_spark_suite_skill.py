"""Offline unit tests for yuanta-spark-suite portable read-only skill."""

from __future__ import annotations

from pathlib import Path
import pytest

PROJECT_ROOT = Path(r"D:\Project\61230Yuanta")
SKILL_ROOT = PROJECT_ROOT / ".agents" / "skills" / "yuanta-spark-suite"
SCRIPTS_DIR = SKILL_ROOT / "scripts"
REFS_DIR = SKILL_ROOT / "references"
RULE_FILE = PROJECT_ROOT / ".agents" / "rules" / "no-real-orders.md"

FORBIDDEN_APIS = (
    "SendStockOrder",
    "SendEmgStockOrder",
    "SendFutureOrder",
    "SendFutureCombined",
    "SendFutureApart",
    "SendAlgoCOOdrStrategy",
    "DeleteAlgoCOOdrStrategy",
    "SendPrefundedMargin",
    "SendStockEarmark",
)


def test_workspace_no_real_orders_rule_exists_and_lists_all_forbidden_apis() -> None:
    assert RULE_FILE.is_file(), f"Missing rule file: {RULE_FILE}"
    text = RULE_FILE.read_text(encoding="utf-8")
    assert "trigger: always_on" in text
    for api in FORBIDDEN_APIS:
        assert api in text, f"Forbidden API {api} missing from no-real-orders.md"


@pytest.mark.parametrize(
    "env_path",
    [PROJECT_ROOT / ".env.example", SKILL_ROOT / ".env.example"],
)
def test_scaffold_env_example_contains_required_keys(env_path: Path) -> None:
    assert env_path.is_file(), f"Missing {env_path}"
    text = env_path.read_text(encoding="utf-8")
    for key in (
        "YUANTA_ENV=PROD",
        "YUANTA_ACCOUNT=",
        "YUANTA_PASSWORD=",
        "YUANTA_LOGIN_MODE=auto",
        "YUANTA_CERT_PATH=",
        "YUANTA_CERT_PASSWORD=",
        "YUANTA_SDK_DIR=",
    ):
        assert key in text, f"Expected {key!r} in {env_path}"


@pytest.mark.parametrize(
    "gitignore_path",
    [PROJECT_ROOT / ".gitignore", SKILL_ROOT / ".gitignore"],
)
def test_scaffold_gitignore_protects_secrets_and_venv(gitignore_path: Path) -> None:
    assert gitignore_path.is_file(), f"Missing {gitignore_path}"
    text = gitignore_path.read_text(encoding="utf-8")
    for pattern in (".env", ".venv/", "*.pfx", "log/", "__pycache__/"):
        assert pattern in text, f"Expected {pattern!r} in {gitignore_path}"


def test_scaffold_setup_scripts_and_requirements() -> None:
    req = SKILL_ROOT / "requirements.txt"
    ps1 = SKILL_ROOT / "setup.ps1"
    sh = SKILL_ROOT / "setup.sh"
    assert req.is_file()
    assert ps1.is_file()
    assert sh.is_file()
    req_text = req.read_text(encoding="utf-8")
    assert "pythonnet" in req_text
    assert "python-dotenv" in req_text


# ---------------------------------------------------------------------------
# Task 2: _client.py tests
# ---------------------------------------------------------------------------

import sys
from types import SimpleNamespace


def _import_client():
    if str(SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(SCRIPTS_DIR))
    import _client

    return _client


class FakeDotNetList(list):
    """Mimics System.Collections.Generic.List[T] with .Add() and .Count."""

    def Add(self, item) -> None:
        self.append(item)

    @property
    def Count(self) -> int:
        return len(self)


class FakeEventHook:
    def __init__(self) -> None:
        self._handlers: list = []

    def __iadd__(self, handler):
        self._handlers.append(handler)
        return self

    def __isub__(self, handler):
        if handler in self._handlers:
            self._handlers.remove(handler)
        return self

    def fire(self, int_mark: int, dw_index: int, str_index: str, handle, value) -> None:
        for h in list(self._handlers):
            h(int_mark, dw_index, str_index, handle, value)


class FakeTrader:
    """In-memory stand-in for YuantaSparkAPITrader driving OnResponse synchronously."""

    def __init__(self, log_dir: str | None = None, *, scripted_responses: dict | None = None) -> None:
        self.log_dir = log_dir
        self.OnResponse = FakeEventHook()
        self.calls: list[tuple] = []
        self._scripted = scripted_responses or {}

    def SetLogType(self, log_type) -> None:
        self.calls.append(("SetLogType", log_type))

    def Open(self, env_mode) -> bool:
        self.calls.append(("Open", env_mode))
        action = self._scripted.get("Open")
        if callable(action):
            action(self)
        else:
            self.OnResponse.fire(0, 1, "", None, "Connect")
        return True

    def Login(self, *args) -> bool:
        self.calls.append(("Login", args))
        action = self._scripted.get("Login")
        if callable(action):
            action(self, args)
        else:
            login_res = SimpleNamespace(
                LoginStatus=SimpleNamespace(MsgCode="0001", MsgContent="OK", Count=1),
                LoginList=FakeDotNetList(
                    [SimpleNamespace(Account=args[-2], Name="TestUser", InvestorID="A123456789", SellerNo=1)]
                ),
            )
            self.OnResponse.fire(1, 100000, "Login", None, login_res)
        return True

    def LogOut(self) -> None:
        self.calls.append(("LogOut",))

    def Close(self) -> None:
        self.calls.append(("Close",))

    def Dispose(self) -> None:
        self.calls.append(("Dispose",))

    def __getattr__(self, name: str):
        def _method(*args):
            self.calls.append((name, args))
            action = self._scripted.get(name)
            if callable(action):
                action(self, args)
            return True

        return _method


def _make_fake_sdk_bundle(scripted_responses: dict | None = None):
    created_traders: list[FakeTrader] = []

    def _trader_factory(*args):
        t = FakeTrader(args[0] if args else None, scripted_responses=scripted_responses)
        created_traders.append(t)
        return t

    class _ListFactory:
        def __class_getitem__(cls, item):
            return FakeDotNetList

    sdk_ns = SimpleNamespace(
        YuantaSparkAPITrader=_trader_factory,
        OnResponseEventHandler=lambda fn: fn,
        enumEnvironmentMode=SimpleNamespace(PROD="PROD", UAT="UAT"),
        enumLogType=SimpleNamespace(COMMON="COMMON"),
        enumMarketType=SimpleNamespace(
            TWSE=1, TWOTC=2, TAIFEX=3, TWEMERGING=4, TWSEODD=5, TWOTCODD=6
        ),
        enumLangType=SimpleNamespace(Normal=0, UTF8=1, SC=2),
        enumStkTickSelectType=lambda v: v,
        KLineType=lambda v: v,
        Quote=lambda: SimpleNamespace(MarketType=None, StockCode=""),
        StkInfo=lambda: SimpleNamespace(MarketType=None, StockCode=""),
        List=_ListFactory,
        created_traders=created_traders,
    )
    return sdk_ns


def test_client_resolve_env_file_priority(tmp_path: Path) -> None:
    _client = _import_client()
    skill_dir = tmp_path / "skill"
    cwd_dir = tmp_path / "cwd"
    skill_dir.mkdir()
    cwd_dir.mkdir()
    explicit = tmp_path / "custom.env"
    explicit.write_text("YUANTA_ENV=PROD\n", encoding="utf-8")
    (skill_dir / ".env").write_text("YUANTA_ENV=UAT\n", encoding="utf-8")
    (cwd_dir / ".env").write_text("YUANTA_ENV=UAT\n", encoding="utf-8")

    assert _client.resolve_env_file(explicit, skill_root=skill_dir, cwd=cwd_dir) == explicit
    assert _client.resolve_env_file(None, skill_root=skill_dir, cwd=cwd_dir) == skill_dir / ".env"
    (skill_dir / ".env").unlink()
    assert _client.resolve_env_file(None, skill_root=skill_dir, cwd=cwd_dir) == cwd_dir / ".env"


def test_client_load_config_windows_store_and_secret_redaction(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _client = _import_client()
    for k in (
        "YUANTA_ENV",
        "YUANTA_ACCOUNT",
        "YUANTA_PASSWORD",
        "YUANTA_LOGIN_MODE",
        "YUANTA_CERT_PATH",
        "YUANTA_CERT_PASSWORD",
        "YUANTA_SDK_DIR",
    ):
        monkeypatch.delenv(k, raising=False)

    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    (sdk_dir / "YuantaSparkAPI.dll").write_bytes(b"fake")
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"YUANTA_ENV=prod\n"
        f"YUANTA_ACCOUNT=S98875005091\n"
        f"YUANTA_PASSWORD=SuperSecretPass!\n"
        f"YUANTA_LOGIN_MODE=auto\n"
        f"YUANTA_SDK_DIR={sdk_dir}\n",
        encoding="utf-8",
    )

    cfg = _client.load_config(env_file, platform_name="win32")
    assert cfg.env == "PROD"
    assert cfg.login_mode == "store"
    assert cfg.cert_path is None
    assert "SuperSecretPass!" not in repr(cfg)
    assert "S98875005091" not in repr(cfg)


def test_client_load_config_pfx_mode_requires_cert(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _client = _import_client()
    for k in ("YUANTA_CERT_PATH", "YUANTA_CERT_PASSWORD"):
        monkeypatch.delenv(k, raising=False)

    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    (sdk_dir / "YuantaSparkAPI.dll").write_bytes(b"fake")
    env_file = tmp_path / ".env"
    env_file.write_text(
        f"YUANTA_ENV=PROD\n"
        f"YUANTA_ACCOUNT=S98875005091\n"
        f"YUANTA_PASSWORD=pw\n"
        f"YUANTA_LOGIN_MODE=pfx\n"
        f"YUANTA_SDK_DIR={sdk_dir}\n",
        encoding="utf-8",
    )

    with pytest.raises(_client.ConfigError, match="YUANTA_CERT_PATH"):
        _client.load_config(env_file, platform_name="win32")


def test_client_normalize_date() -> None:
    _client = _import_client()
    assert _client.normalize_date("2026-12-30") == "2026/12/30"
    assert _client.normalize_date("2026/01/05") == "2026/01/05"
    with pytest.raises(ValueError):
        _client.normalize_date("20261230")
    with pytest.raises(ValueError):
        _client.normalize_date("2026-02-30")


def test_session_happy_path_and_cleanup(tmp_path: Path) -> None:
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    (sdk_dir / "YuantaSparkAPI.dll").write_bytes(b"fake")

    cfg = _client.SparkConfig(
        env="PROD",
        account="S98875005091",
        password="pw",
        login_mode="store",
        cert_path=None,
        cert_password=None,
        sdk_dir=sdk_dir,
        timeout_sec=2.0,
        log_dir=tmp_path / "log",
    )

    payload = SimpleNamespace(QueryWatchList=FakeDotNetList([]))
    bundle = _make_fake_sdk_bundle(
        {
            "GetWatchListAll": lambda trader, args: trader.OnResponse.fire(
                1, 500016, "GetWatchListAll", None, payload
            )
        }
    )

    with _client.SparkSession(cfg, sdk_bundle=bundle, throttle_sec=0.0) as sess:
        res = sess.request("GetWatchListAll", lambda t: t.GetWatchListAll(sess.account, FakeDotNetList()))
        assert res is payload

    trader = bundle.created_traders[0]
    call_names = [c[0] for c in trader.calls]
    assert call_names[:2] == ["SetLogType", "Open"]
    assert ("Login", ("S98875005091", "pw")) in trader.calls
    assert call_names[-3:] == ["LogOut", "Close", "Dispose"]


def test_session_pfx_login_uses_4_args(tmp_path: Path) -> None:
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    cert = tmp_path / "cert.pfx"
    cert.write_bytes(b"pfx")

    cfg = _client.SparkConfig(
        env="PROD",
        account="S98875005091",
        password="pw",
        login_mode="pfx",
        cert_path=cert,
        cert_password="cpw",
        sdk_dir=sdk_dir,
        timeout_sec=2.0,
        log_dir=tmp_path / "log",
    )
    bundle = _make_fake_sdk_bundle()
    with _client.SparkSession(cfg, sdk_bundle=bundle, throttle_sec=0.0):
        pass
    trader = bundle.created_traders[0]
    assert ("Login", (str(cert), "cpw", "S98875005091", "pw")) in trader.calls


@pytest.mark.parametrize("dw_index", [5, 13, 14])
def test_session_error_and_rate_limit_unblocks_and_cleans_up(tmp_path: Path, dw_index: int) -> None:
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    cfg = _client.SparkConfig(
        env="PROD",
        account="S98875005091",
        password="pw",
        login_mode="store",
        cert_path=None,
        cert_password=None,
        sdk_dir=sdk_dir,
        timeout_sec=2.0,
        log_dir=tmp_path / "log",
    )
    bundle = _make_fake_sdk_bundle(
        {
            "GetWatchListAll": lambda trader, args: trader.OnResponse.fire(
                1, dw_index, "", None, f"error-{dw_index}"
            )
        }
    )
    with pytest.raises(_client.SparkAPIError) as exc_info:
        with _client.SparkSession(cfg, sdk_bundle=bundle, throttle_sec=0.0) as sess:
            sess.request("GetWatchListAll", lambda t: t.GetWatchListAll(sess.account, FakeDotNetList()))
    assert exc_info.value.dw_index == dw_index
    trader = bundle.created_traders[0]
    assert [c[0] for c in trader.calls[-3:]] == ["LogOut", "Close", "Dispose"]


def test_session_timeout_raises_and_cleans_up(tmp_path: Path) -> None:
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    cfg = _client.SparkConfig(
        env="PROD",
        account="S98875005091",
        password="pw",
        login_mode="store",
        cert_path=None,
        cert_password=None,
        sdk_dir=sdk_dir,
        timeout_sec=0.1,
        log_dir=tmp_path / "log",
    )
    bundle = _make_fake_sdk_bundle({"GetWatchListAll": lambda trader, args: None})
    with pytest.raises(TimeoutError):
        with _client.SparkSession(cfg, sdk_bundle=bundle, throttle_sec=0.0) as sess:
            sess.request("GetWatchListAll", lambda t: t.GetWatchListAll(sess.account, FakeDotNetList()))
    trader = bundle.created_traders[0]
    assert [c[0] for c in trader.calls[-3:]] == ["LogOut", "Close", "Dispose"]


# ---------------------------------------------------------------------------
# Task 3: query_quote.py & query_kline.py tests
# ---------------------------------------------------------------------------

import json


def _make_cfg(tmp_path: Path):
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir(exist_ok=True)
    return _client.SparkConfig(
        env="PROD",
        account="S98875005091",
        password="pw",
        login_mode="store",
        cert_path=None,
        cert_password=None,
        sdk_dir=sdk_dir,
        timeout_sec=2.0,
        log_dir=tmp_path / "log",
    )


def test_query_quote_snapshot_and_600_limit(tmp_path: Path) -> None:
    _client = _import_client()
    import query_quote

    row = SimpleNamespace(
        MarketNo="TWSE",
        StkCode="2330",
        StkName="台積電",
        YstPrice=1000.0,
        OpenRefPrice=1000.0,
        OpenPrice=1010.0,
        HighPrice=1025.0,
        LowPrice=1005.0,
        DealPrice=1020.0,
        BuyPrice=1015.0,
        SellPrice=1020.0,
        TotalVol=32500,
        TotalDealAmt=33000000,
        UpStopPrice=1100.0,
        DownStopPrice=900.0,
        Time=SimpleNamespace(Hour=13, Minute=30, Second=0, Millisecond=0),
    )
    bundle = _make_fake_sdk_bundle(
        {
            "GetWatchListAll": lambda trader, args: trader.OnResponse.fire(
                1, 500016, "GetWatchListAll", None, SimpleNamespace(QueryWatchList=FakeDotNetList([row]))
            )
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        items = query_quote.fetch_quote_snapshot(sess, ["2330"], market="TWSE")
        assert len(items) == 1
        assert items[0]["symbol"] == "2330"
        assert items[0]["deal_price"] == 1020.0
        md = query_quote.render_snapshot_markdown(items)
        assert "台積電" in md and "1020" in md

        with pytest.raises(ValueError, match="600"):
            query_quote.fetch_quote_snapshot(sess, [str(i) for i in range(601)], market="TWSE")


def test_query_quote_info_ticks_classify(tmp_path: Path) -> None:
    _client = _import_client()
    import query_quote

    info_row = SimpleNamespace(
        MarketNo="TWSE",
        StockCode="2330",
        Dayoffmark="Y",
        Creditpercent=60,
        Lendpercent=90,
        Creditremnants=1000,
        Lendremnants=500,
        LendSellMark="Y",
        RecallDate="",
        LendQty=100,
        StockWarning=FakeDotNetList(["正常"]),
        UpdateDate="2026/12/30",
    )
    tick_row = SimpleNamespace(
        TimeStamp="09:00:01",
        DealPrice=1010.0,
        DealVol=50,
        BuyPrice=1005.0,
        SellPrice=1010.0,
        SeqNo=1,
        InOutFlag=1,
    )
    cls_row = SimpleNamespace(Price=1010.0, InDealVol=120, OutDealVol=230, TotalDealVol=350)

    bundle = _make_fake_sdk_bundle(
        {
            "GetStockInformation": lambda t, a: t.OnResponse.fire(
                1, 20100027, "GetStockInformation", None, SimpleNamespace(StockInformationList=FakeDotNetList([info_row]))
            ),
            "GetStkTickDetail": lambda t, a: t.OnResponse.fire(
                1, 500012, "GetStkTickDetail", None, SimpleNamespace(MarketNo="TWSE", StockCode="2330", StickDetailList=FakeDotNetList([tick_row]))
            ),
            "GetStkClassifyPrice": lambda t, a: t.OnResponse.fire(
                1, 500041, "GetStkClassifyPrice", None, SimpleNamespace(Date="2026/12/30", MarketNo="TWSE", StockCode="2330", ClassifyPriceList=FakeDotNetList([cls_row]))
            ),
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        infos = query_quote.fetch_stock_info(sess, ["2330"], market="TWSE")
        assert infos[0]["symbol"] == "2330" and infos[0]["day_trade_mark"] == "Y"
        ticks = query_quote.fetch_tick_detail(sess, "2330", market="TWSE", tick_type=1)
        assert ticks[0]["deal_price"] == 1010.0
        cls_rows = query_quote.fetch_classify_price(sess, "2330", market="TWSE")
        assert cls_rows[0]["total_vol"] == 350


def test_query_kline_range_validation_and_fetch(tmp_path: Path) -> None:
    _client = _import_client()
    import query_kline

    assert query_kline.validate_kline_range("D", "2026-01-01", "2026-12-30") == ("2026/01/01", "2026/12/30")
    with pytest.raises(ValueError, match="1m"):
        query_kline.validate_kline_range("1m", "2026-12-01", "2026-12-05")
    with pytest.raises(ValueError, match="5m"):
        query_kline.validate_kline_range("5m", "2026-12-01", "2026-12-10")
    with pytest.raises(ValueError, match="D"):
        query_kline.validate_kline_range("D", "2025-01-01", "2026-12-30")
    with pytest.raises(ValueError):
        query_kline.validate_kline_range("D", "2026-12-30", "2026-12-01")

    bar = SimpleNamespace(
        TimeStamp=SimpleNamespace(Year=2026, Month=12, Day=30, Hour=0, Minute=0, Second=0),
        OpenPrice=1000.0,
        HighPrice=1030.0,
        LowPrice=995.0,
        ClosePrice=1025.0,
        DealVol=45000,
    )
    bundle = _make_fake_sdk_bundle(
        {
            "GetKLine": lambda t, a: t.OnResponse.fire(
                1, 500017, "GetKLine", None, SimpleNamespace(MarketNo="TWSE", StockCode="2330", KLineList=FakeDotNetList([bar]))
            )
        }
    )
    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        bars = query_kline.fetch_kline(sess, "2330", "TWSE", "D", "2026-12-01", "2026-12-30")
        assert len(bars) == 1
        assert bars[0]["close"] == 1025.0
        md = query_kline.render_kline_markdown("2330", "D", bars)
        assert "1025" in md
        assert json.loads(json.dumps(bars))[0]["volume"] == 45000


# ---------------------------------------------------------------------------
# Task 4: query_accounting.py & query_reports.py tests
# ---------------------------------------------------------------------------


def test_query_accounting_summary_tolerates_bank_error(tmp_path: Path) -> None:
    _client = _import_client()
    import query_accounting

    stk_row = SimpleNamespace(
        Account="S98875005091",
        TradeKind=0,
        MarketNo="TWSE",
        MarketName="上市",
        StkCode="2330",
        StkName="台積電",
        StockQty=1000,
        TradingQty=1000,
        Price=980.0,
        Cost=980000.0,
        MarketPrice=1020.0,
        ReturnAmt=40000.0,
        MarketAmt=1020000.0,
        CurrencyType="TWD",
    )
    outlay_row = SimpleNamespace(
        Account="S98875005091", SettlementDay="2026/12/31", SettlementAmt=-15000.0
    )

    bundle = _make_fake_sdk_bundle(
        {
            "GetStoreSummary": lambda t, a: t.OnResponse.fire(
                1,
                20103022,
                "GetStoreSummary",
                None,
                SimpleNamespace(StkStoreList=FakeDotNetList([stk_row]), OVStkStoreList=FakeDotNetList([])),
            ),
            "GetBankBalance": lambda t, a: t.OnResponse.fire(
                1, 5, "", None, "無銀行餘額查詢權限"
            ),
            "GetStkTransactionOutlay": lambda t, a: t.OnResponse.fire(
                1,
                201041010,
                "GetStkTransactionOutlay",
                None,
                SimpleNamespace(TransactionOutlayList=FakeDotNetList([outlay_row])),
            ),
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        summary = query_accounting.fetch_accounting_summary(sess)
        assert len(summary["inventory"]) == 1
        assert summary["bank_error"] is not None
        assert len(summary["outlay"]) == 1
        md = query_accounting.render_summary_markdown(summary)
        assert "台積電" in md and "無銀行餘額查詢權限" in md and "2026/12/31" in md


def test_query_accounting_unrealized_cost_reflection_and_realized(tmp_path: Path) -> None:
    _client = _import_client()
    import query_accounting

    class ReflectedUnrealizedItem:
        Account = "S98875005091"
        TradeKind = 0
        MarketNo = "TWSE"
        StkCode = "2330"
        StockQty = 1000
        Price = 950.0
        TradeDate = "2026/11/01"
        Interest = 0
        ReturnAmt = 70000.0
        MarketAmt = 1020000.0

        def GetType(self):
            return SimpleNamespace(
                GetField=lambda name, flags=None: SimpleNamespace(GetValue=lambda obj: 950000.0)
                if name == "Cost"
                else None
            )

    realized_row = SimpleNamespace(
        Account="S98875005091",
        MarketNo="TWSE",
        StkCode="2885",
        TradeDate="2026/12/20",
        TradeKind=0,
        Price=35.5,
        Qty=2000,
        ProfitLoss=3200.0,
        OrderNo="A0001",
        Charge=100,
        Cost=67800.0,
        Tax=213,
        TotalAMT=71000.0,
    )

    bundle = _make_fake_sdk_bundle(
        {
            "GetUnrealizedGainLossDetail": lambda t, a: t.OnResponse.fire(
                1,
                201031018,
                "GetUnrealizedGainLossDetail",
                None,
                SimpleNamespace(UnGainLossDetailList=FakeDotNetList([ReflectedUnrealizedItem()])),
            ),
            "GetHisRealizedGainLoss": lambda t, a: t.OnResponse.fire(
                1,
                201021011,
                "GetHisRealizedGainLoss",
                None,
                SimpleNamespace(RealizedGainLossList=FakeDotNetList([realized_row])),
            ),
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        un = query_accounting.fetch_unrealized(sess, "2330", "TWSE")
        assert un[0]["cost"] == 950000.0
        re = query_accounting.fetch_realized(sess, "2026-12-01", "2026-12-30")
        assert re[0]["symbol"] == "2885" and re[0]["profit_loss"] == 3200.0


def test_query_reports_merge_detail_and_trade(tmp_path: Path) -> None:
    _client = _import_client()
    import query_reports

    ydate = SimpleNamespace(ushtYear=2026, bytMon=12, bytDay=30)
    ytime = SimpleNamespace(bytHour=9, bytMin=5, bytSec=12, ushtMSec=100)
    merge_row = SimpleNamespace(
        Account="S98875005091",
        OrderNo="B001",
        MarketNo="TWSE",
        CompanyNo="2330",
        StkCName="台積電",
        OrderDate=ydate,
        OrderTime=ytime,
        BS="B",
        Price=1010.0,
        AvgDealPrice=1010.0,
        OrderQty=1000,
        OkQty=1000,
        OrderStatus="完全成交",
        OrderErrorNo="",
    )
    stk_order = SimpleNamespace(
        Account="S98875005091",
        TradeDate=ydate,
        AcceptDate=ydate,
        AcceptTime=ytime,
        MarketName="上市",
        CompanyNo="2330",
        StkName="台積電",
        BS="B",
        Price=1010.0,
        BeforeQty=1000,
        AfterQty=1000,
        OkQty=1000,
        OrderStatus="完全成交",
        OrderNo="B001",
        ErrorMessage="",
    )
    stk_trade = SimpleNamespace(
        Account="S98875005091",
        MarketName="上市",
        CompanyNo="2330",
        StkName="台積電",
        BS="B",
        OkQty=1000,
        OPrice=1010.0,
        SPrice=1010.0,
        DateTime=SimpleNamespace(Year=2026, Month=12, Day=30, Hour=9, Minute=5, Second=13),
        OrderNo="B001",
    )

    bundle = _make_fake_sdk_bundle(
        {
            "GetRealReportMerge": lambda t, a: t.OnResponse.fire(
                1, 100016, "GetRealReportMerge", None, SimpleNamespace(RealReportMergeList=FakeDotNetList([merge_row]))
            ),
            "GetOrderTradeReport": lambda t, a: t.OnResponse.fire(
                1,
                20101018,
                "GetOrderTradeReport",
                None,
                SimpleNamespace(
                    StkOrderList=FakeDotNetList([stk_order]),
                    StkTradeList=FakeDotNetList([stk_trade]),
                ),
            ),
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        merges = query_reports.fetch_real_report_merge(sess)
        assert merges[0]["order_no"] == "B001"
        trade_data = query_reports.fetch_order_trade_report(sess)
        assert len(trade_data["orders"]) == 1 and len(trade_data["trades"]) == 1
        md = query_reports.render_trade_report_markdown(trade_data)
        assert "台積電" in md and "B001" in md


# ---------------------------------------------------------------------------
# Task 5: query_conditions.py & query_futures.py tests
# ---------------------------------------------------------------------------


def test_query_conditions_active_history_and_safety_notice(tmp_path: Path) -> None:
    _client = _import_client()
    import query_conditions

    active_row = SimpleNamespace(
        Account="S98875005091",
        StrategyType="1",
        StrategyNo="K001",
        OrdDateTime="2026/12/30 09:00:00",
        StrategyStatus="SstWorking",
        OrdStatus="監控中",
        MarketType="TWSE",
        StkCode="2330",
        Condition="成交價 >= 1050",
        OrderKind="現股賣出",
        Price="1050",
        OrderQty=1000,
        DealQty=0,
        RestQty=1000,
        SDate="2026/12/01",
        EDate="2026/12/31",
        OrderTypeMsg="停損利",
        HighPx=0.0,
        TriggerPx="1050",
        DetailList=FakeDotNetList([]),
    )
    his_row = SimpleNamespace(
        Account="S98875005091",
        StrategyType="1",
        StrategyNo="K000",
        OrdDateTime="2026/12/15 09:00:00",
        TermiateDate="2026/12/20",
        CancelDate="",
        StrategyStatus="SstCompleted",
        OrdStatus="已完成",
        MarketType="TWSE",
        StkCode="2885",
        Condition="成交價 <= 34",
        OrderKind="現股賣出",
        Price="34",
        OrderQty=1000,
        DealQty=1000,
        RestQty=0,
        SDate="2026/12/01",
        EDate="2026/12/31",
        OrderTypeMsg="停損利",
        HighPx=0.0,
        TriggerPx="34",
        DetailList=FakeDotNetList([]),
    )

    bundle = _make_fake_sdk_bundle(
        {
            "GetConditionStrategy": lambda t, a: t.OnResponse.fire(
                1, 100003, "GetConditionStrategy", None, SimpleNamespace(ConditionStrategyList=FakeDotNetList([active_row]))
            ),
            "GetHisConditionStrategy": lambda t, a: t.OnResponse.fire(
                1, 100004, "GetHisConditionStrategy", None, SimpleNamespace(HisConditionStrategyList=FakeDotNetList([his_row]))
            ),
        }
    )

    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle, throttle_sec=0.0) as sess:
        active = query_conditions.fetch_active_conditions(sess, strategy_type=6, symbol="")
        hist = query_conditions.fetch_history_conditions(sess, strategy_type=6, symbol="", start_date="2026-12-01", end_date="2026-12-30")
        assert active[0]["strategy_no"] == "K001"
        assert hist[0]["terminate_date"] == "2026/12/20"
        md = query_conditions.render_conditions_markdown(active=active, history=hist)
        assert "唯讀查詢" in md and "K001" in md and "K000" in md


def test_query_futures_probe_success_and_permission_denied(tmp_path: Path) -> None:
    _client = _import_client()
    import query_futures

    fut_row = SimpleNamespace(
        MarketNo="TAIFEX",
        StkCode="TXF1",
        StkName="台指近",
        YstPrice=23000.0,
        OpenPrice=23050.0,
        HighPrice=23120.0,
        LowPrice=22980.0,
        DealPrice=23100.0,
        BuyPrice=23099.0,
        SellPrice=23100.0,
        TotalVol=51234,
        Time=SimpleNamespace(Hour=10, Minute=0, Second=0, Millisecond=0),
    )
    bundle_ok = _make_fake_sdk_bundle(
        {
            "GetWatchListAll": lambda t, a: t.OnResponse.fire(
                1, 500016, "GetWatchListAll", None, SimpleNamespace(QueryWatchList=FakeDotNetList([fut_row]))
            )
        }
    )
    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle_ok, throttle_sec=0.0) as sess:
        probe = query_futures.probe_futures_quotes(sess, ["TXF1"])
        assert probe["status"] == "ok"
        assert probe["items"][0]["deal_price"] == 23100.0
        md = query_futures.render_futures_probe_markdown(probe)
        assert "TXF1" in md and "23100" in md

    bundle_denied = _make_fake_sdk_bundle(
        {
            "GetWatchListAll": lambda t, a: t.OnResponse.fire(
                1, 5, "", None, "無期貨報價權限"
            )
        }
    )
    with _client.SparkSession(_make_cfg(tmp_path), sdk_bundle=bundle_denied, throttle_sec=0.0) as sess:
        probe_denied = query_futures.probe_futures_quotes(sess, ["TXF1"])
        assert probe_denied["status"] == "permission_denied"
        assert probe_denied["dw_index"] == 5
        md_denied = query_futures.render_futures_probe_markdown(probe_denied)
        assert "權限不足" in md_denied or "dwIndex=5" in md_denied


# ---------------------------------------------------------------------------
# Task 6: SKILL.md, README.md & static no-order safety audit tests
# ---------------------------------------------------------------------------

import re


def test_skill_md_frontmatter_and_reference_links() -> None:
    skill_md = SKILL_ROOT / "SKILL.md"
    readme_md = SKILL_ROOT / "README.md"
    assert skill_md.is_file()
    assert readme_md.is_file()

    text = skill_md.read_text(encoding="utf-8")
    m = re.match(r"^---\r?\n(.*?)\r?\n---", text, flags=re.DOTALL)
    assert m is not None, "SKILL.md must start with YAML frontmatter"
    fm = m.group(1)
    assert "name: yuanta-spark-suite" in fm
    desc_match = re.search(r"description:\s*>?-?\s*\r?\n(.*)", fm, flags=re.DOTALL)
    assert desc_match is not None
    desc = " ".join(line.strip() for line in desc_match.group(1).splitlines() if line.strip())
    assert desc.startswith("Use when")
    assert len(desc) <= 1024

    for ref_name in (
        "01-quote.md",
        "02-kline.md",
        "03-accounting.md",
        "04-reports.md",
        "05-conditions.md",
        "06-futures.md",
    ):
        assert (REFS_DIR / ref_name).is_file(), f"Missing reference doc {ref_name}"
        assert f"./references/{ref_name}" in text, f"SKILL.md missing link to {ref_name}"


def test_static_audit_no_script_calls_forbidden_write_apis() -> None:
    py_files = sorted(SCRIPTS_DIR.glob("*.py"))
    assert len(py_files) == 7  # _client.py + 6 query scripts
    for path in py_files:
        text = path.read_text(encoding="utf-8")
        if path.name == "_client.py":
            # Strip the FORBIDDEN_WRITE_METHODS constant block before checking for calls.
            text = re.sub(
                r"FORBIDDEN_WRITE_METHODS:.*?^\)",
                "",
                text,
                flags=re.DOTALL | re.MULTILINE,
            )
        for api in FORBIDDEN_APIS:
            assert api not in text, f"Forbidden write API {api} found in {path.name}"


# ---------------------------------------------------------------------------
# Final review fix pass: pre-login validation & clr init error wrapping
# ---------------------------------------------------------------------------


def test_cli_validates_args_before_loading_config_or_login(monkeypatch: pytest.MonkeyPatch) -> None:
    import query_accounting
    import query_kline
    import query_quote

    called = {"load_config": 0}

    def _boom(*args, **kwargs):
        called["load_config"] += 1
        raise AssertionError("load_config should not be called on invalid CLI args")

    monkeypatch.setattr(query_accounting, "load_config", _boom)
    monkeypatch.setattr(query_kline, "load_config", _boom)
    monkeypatch.setattr(query_quote, "load_config", _boom)

    with pytest.raises(SystemExit):
        query_accounting.main(["--only", "unrealized"])
    with pytest.raises(SystemExit):
        query_accounting.main(["--only", "realized", "--from", "2026-12-01"])
    with pytest.raises(ValueError, match="1m"):
        query_kline.main(["--symbol", "2330", "--timeframe", "1m", "--from", "2026-12-01", "--to", "2026-12-05"])
    with pytest.raises(ValueError, match="600"):
        query_quote.main([str(i) for i in range(601)])

    assert called["load_config"] == 0


def test_load_yuanta_sdk_wraps_clr_import_failure_as_spark_runtime_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _client = _import_client()
    sdk_dir = tmp_path / "sdk"
    sdk_dir.mkdir()
    (sdk_dir / "YuantaSparkAPI.dll").write_bytes(b"fake")

    fake_pythonnet = SimpleNamespace(
        load=lambda *a, **kw: None,
        set_runtime=lambda rt: None,
    )
    monkeypatch.setitem(sys.modules, "pythonnet", fake_pythonnet)

    real_import = __import__

    def _failing_import(name, *args, **kwargs):
        if name == "clr":
            raise RuntimeError("simulated coreclr init failure")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", _failing_import)

    with pytest.raises(_client.SparkRuntimeError, match="DOTNET_ROOT"):
        _client.load_yuanta_sdk(sdk_dir)
