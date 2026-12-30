"""Self-contained configuration loader, .NET 8 SDK bridge, and strictly read-only
synchronous session wrapper for Yuanta SPARK API (`YuantaSparkAPI.dll`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Callable, Iterable, Sequence

from dotenv import dotenv_values

SKILL_ROOT = Path(__file__).resolve().parents[1]
_ALLOWED_ENVS = ("PROD", "UAT")
_ALLOWED_LOGIN_MODES = ("auto", "store", "pfx")

# Strictly forbidden write / order / strategy-mutation / fund-mutation APIs.
# Kept here as a single source of truth for static safety audits.
FORBIDDEN_WRITE_METHODS: tuple[str, ...] = (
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

MARKET_TYPE_MAP: dict[str, str] = {
    "TWSE": "TWSE",
    "TWOTC": "TWOTC",
    "TAIFEX": "TAIFEX",
    "TWEMERGING": "TWEMERGING",
    "TWSEODD": "TWSEODD",
    "TWOTCODD": "TWOTCODD",
}

DW_INDEX_DESCRIPTIONS: dict[int, str] = {
    2: "連線中斷 (Disconnect)",
    3: "尚未登入或網路異常",
    4: "輸入的登入帳號錯誤或需下載新版 API",
    5: "功能代碼錯誤或權限不足",
    6: "訂閱即時回報失敗",
    7: "SocketRPRead 失敗",
    9: "加簽失敗或憑證異常",
    10: "已登出 (Logout)",
    11: "帳號資訊異常",
    12: "取得已訂閱商品清單異常",
    13: "使用頻率限制觸發（請勿重試，稍候再查詢）",
    14: "安控停權觸發（已立即中止操作）",
}


class ConfigError(ValueError):
    """Raised when required Yuanta SPARK credentials or paths are missing or invalid."""


class SparkRuntimeError(RuntimeError):
    """Raised when .NET 8 / pythonnet / YuantaSparkAPI.dll cannot be loaded."""


class SparkAPIError(RuntimeError):
    """Raised when Yuanta SPARK server returns a non-success status or error event."""

    def __init__(self, message: str, *, dw_index: int | None = None, api_message: str = "") -> None:
        super().__init__(message)
        self.dw_index = dw_index
        self.api_message = api_message


@dataclass(frozen=True)
class SparkConfig:
    env: str
    account: str = field(repr=False)
    password: str = field(repr=False)
    login_mode: str
    cert_path: Path | None
    cert_password: str | None = field(repr=False)
    sdk_dir: Path
    timeout_sec: float = 15.0
    log_dir: Path | None = None


def resolve_env_file(
    env_file: Path | str | None = None,
    *,
    skill_root: Path = SKILL_ROOT,
    cwd: Path | None = None,
) -> Path | None:
    """Resolve .env path in order: explicit --env-file -> skill/.env -> cwd/.env."""
    if env_file is not None:
        return Path(env_file)
    skill_env = skill_root / ".env"
    if skill_env.is_file():
        return skill_env
    work_dir = cwd if cwd is not None else Path.cwd()
    cwd_env = work_dir / ".env"
    if cwd_env.is_file():
        return cwd_env
    return None


def resolve_sdk_dir(
    raw_sdk_dir: str | None,
    *,
    skill_root: Path = SKILL_ROOT,
    cwd: Path | None = None,
) -> Path:
    """Resolve the directory containing YuantaSparkAPI.dll."""
    if raw_sdk_dir and raw_sdk_dir.strip():
        return Path(raw_sdk_dir.strip())

    work_dir = cwd if cwd is not None else Path.cwd()
    candidates = [
        work_dir / "YuantaSparkAPI_win-x64_Python",
        skill_root / "YuantaSparkAPI_win-x64_Python",
    ]
    for parent in skill_root.parents:
        candidates.append(parent / "YuantaSparkAPI_win-x64_Python")

    for candidate in candidates:
        if (candidate / "YuantaSparkAPI.dll").is_file():
            return candidate
    return candidates[0]


def _get_raw(values: dict[str, str | None], key: str) -> str | None:
    raw = values.get(key)
    if raw is None or raw == "":
        raw = os.environ.get(key)
    return raw


def _get_required(values: dict[str, str | None], key: str) -> str:
    raw = _get_raw(values, key)
    if raw is None or raw.strip() == "":
        raise ConfigError(
            f"Missing required environment variable: {key}. "
            "Copy .env.example to .env and fill in your Yuanta SPARK credentials."
        )
    return raw


def load_config(
    env_file: Path | str | None = None,
    *,
    skill_root: Path = SKILL_ROOT,
    cwd: Path | None = None,
    check_paths: bool = True,
    platform_name: str | None = None,
) -> SparkConfig:
    """Load and validate SparkConfig from .env and/or process environment."""
    resolved = resolve_env_file(env_file, skill_root=skill_root, cwd=cwd)
    if env_file is not None and resolved is not None and not resolved.is_file():
        raise ConfigError(f"Specified env file not found: {resolved}")

    file_values: dict[str, str | None] = dict(dotenv_values(resolved)) if resolved is not None else {}

    env = (_get_raw(file_values, "YUANTA_ENV") or "PROD").strip().upper()
    if env not in _ALLOWED_ENVS:
        raise ConfigError(f"Invalid YUANTA_ENV={env!r}; expected one of {_ALLOWED_ENVS}.")

    account = _get_required(file_values, "YUANTA_ACCOUNT").strip()
    password = _get_required(file_values, "YUANTA_PASSWORD")

    raw_mode = (_get_raw(file_values, "YUANTA_LOGIN_MODE") or "auto").strip().lower()
    if raw_mode not in _ALLOWED_LOGIN_MODES:
        raise ConfigError(
            f"Invalid YUANTA_LOGIN_MODE={raw_mode!r}; expected one of {_ALLOWED_LOGIN_MODES}."
        )

    plat = platform_name if platform_name is not None else sys.platform
    effective_mode = ("store" if plat == "win32" else "pfx") if raw_mode == "auto" else raw_mode

    cert_path_raw = (_get_raw(file_values, "YUANTA_CERT_PATH") or "").strip()
    cert_password_raw = _get_raw(file_values, "YUANTA_CERT_PASSWORD")
    cert_path: Path | None = Path(cert_path_raw) if cert_path_raw else None
    cert_password: str | None = cert_password_raw if (cert_password_raw is not None and cert_password_raw != "") else None

    if effective_mode == "pfx":
        if cert_path is None:
            raise ConfigError(
                "Missing required environment variable: YUANTA_CERT_PATH "
                "(required when YUANTA_LOGIN_MODE=pfx or on macOS/Linux)."
            )
        if cert_password is None:
            raise ConfigError(
                "Missing required environment variable: YUANTA_CERT_PASSWORD "
                "(required when YUANTA_LOGIN_MODE=pfx or on macOS/Linux)."
            )
        if check_paths and not cert_path.is_file():
            raise ConfigError(f"Certificate file not found: {cert_path}")

    sdk_dir = resolve_sdk_dir(_get_raw(file_values, "YUANTA_SDK_DIR"), skill_root=skill_root, cwd=cwd)
    if check_paths and not (sdk_dir / "YuantaSparkAPI.dll").is_file():
        raise ConfigError(
            f"YuantaSparkAPI.dll not found under YUANTA_SDK_DIR={sdk_dir}. "
            "Set YUANTA_SDK_DIR in .env to the extracted official YuantaSparkAPI folder."
        )

    timeout_raw = (_get_raw(file_values, "YUANTA_TIMEOUT_SEC") or "15").strip()
    try:
        timeout_sec = float(timeout_raw)
        if timeout_sec <= 0:
            raise ValueError
    except ValueError as exc:
        raise ConfigError(f"Invalid YUANTA_TIMEOUT_SEC={timeout_raw!r}; expected positive number.") from exc

    log_dir_raw = (_get_raw(file_values, "YUANTA_LOG_DIR") or "").strip()
    log_dir = Path(log_dir_raw) if log_dir_raw else (skill_root / "log")

    return SparkConfig(
        env=env,
        account=account,
        password=password,
        login_mode=effective_mode,
        cert_path=cert_path,
        cert_password=cert_password,
        sdk_dir=sdk_dir,
        timeout_sec=timeout_sec,
        log_dir=log_dir,
    )


def normalize_date(raw: str) -> str:
    """Validate and normalize YYYY-MM-DD or YYYY/MM/DD to Yuanta's YYYY/MM/DD format."""
    cleaned = raw.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            dt = datetime.strptime(cleaned, fmt)
            return dt.strftime("%Y/%m/%d")
        except ValueError:
            continue
    raise ValueError(f"Invalid date {raw!r}; expected YYYY-MM-DD or YYYY/MM/DD.")


def load_yuanta_sdk(sdk_dir: Path) -> Any:
    """Load .NET 8 coreclr runtime via pythonnet and import read-only YuantaOneAPI types."""
    if not (sdk_dir / "YuantaSparkAPI.dll").is_file():
        raise SparkRuntimeError(f"YuantaSparkAPI.dll not found in {sdk_dir}")

    try:
        from pythonnet import load as pythonnet_load, set_runtime
    except ImportError as exc:
        raise SparkRuntimeError(
            "pythonnet is not installed. Run setup.ps1 (Windows) or setup.sh (macOS/Linux) first."
        ) from exc

    runtime_config = sdk_dir / "YuantaSparkAPI.runtimeconfig.json"
    load_errors: list[str] = []
    loaded = False

    # 1. Try standard system .NET 8 coreclr first.
    try:
        pythonnet_load("coreclr")
        loaded = True
    except Exception as exc:
        load_errors.append(f"system coreclr: {exc}")

    # 2. Fallback: try bundled coreclr inside official SDK package via clr_loader.
    if not loaded:
        try:
            from clr_loader import get_coreclr

            kwargs: dict[str, Any] = {}
            if runtime_config.is_file():
                kwargs["runtime_config"] = str(runtime_config)
            if (sdk_dir / "coreclr.dll").is_file() or (sdk_dir / "libcoreclr.so").is_file() or (
                sdk_dir / "libcoreclr.dylib"
            ).is_file():
                kwargs["dotnet_root"] = str(sdk_dir)
            rt = get_coreclr(**kwargs)
            set_runtime(rt)
            loaded = True
        except Exception as exc:
            load_errors.append(f"bundled coreclr: {exc}")

    if not loaded:
        raise SparkRuntimeError(
            "Failed to initialize .NET 8 (coreclr) runtime. "
            "Install .NET 8.0 SDK/Runtime (https://dotnet.microsoft.com/download/dotnet/8.0) "
            "and ensure DOTNET_ROOT is set if needed. Details: " + "; ".join(load_errors)
        )

    try:
        import clr  # type: ignore[import-not-found]
    except Exception as exc:
        raise SparkRuntimeError(
            "Failed to initialize .NET 8 (coreclr) runtime when importing clr. "
            "Install .NET 8.0 SDK/Runtime (https://dotnet.microsoft.com/download/dotnet/8.0) "
            f"and ensure DOTNET_ROOT is set if needed. Details: {exc}"
        ) from exc

    clr.AddReference("System.Collections")
    from System.Collections.Generic import List  # type: ignore[import-not-found]

    sdk_str = str(sdk_dir.resolve())
    if sdk_str not in sys.path:
        sys.path.insert(0, sdk_str)
    if sys.platform == "win32" and hasattr(os, "add_dll_directory"):
        os.add_dll_directory(sdk_str)

    try:
        clr.AddReference("YuantaSparkAPI")
    except Exception as exc:
        raise SparkRuntimeError(f"Failed to load YuantaSparkAPI.dll from {sdk_dir}: {exc}") from exc

    from types import SimpleNamespace
    import YuantaOneAPI as yapi  # type: ignore[import-not-found]

    return SimpleNamespace(
        YuantaSparkAPITrader=yapi.YuantaSparkAPITrader,
        OnResponseEventHandler=yapi.OnResponseEventHandler,
        enumEnvironmentMode=yapi.enumEnvironmentMode,
        enumLogType=yapi.enumLogType,
        enumMarketType=yapi.enumMarketType,
        enumLangType=yapi.enumLangType,
        enumStkTickSelectType=yapi.enumStkTickSelectType,
        KLineType=yapi.KLineType,
        Quote=yapi.Quote,
        StkInfo=yapi.StkInfo,
        List=List,
    )


def resolve_market_enum(sdk_bundle: Any, market: str) -> Any:
    """Resolve market string (TWSE/TWOTC/TAIFEX/TWEMERGING/TWSEODD/TWOTCODD) to enumMarketType."""
    key = market.strip().upper()
    if key not in MARKET_TYPE_MAP:
        raise ValueError(f"Unsupported market {market!r}; expected one of {tuple(MARKET_TYPE_MAP)}.")
    return getattr(sdk_bundle.enumMarketType, MARKET_TYPE_MAP[key])


class SparkSession:
    """Short-lived, strictly read-only synchronous wrapper over YuantaSparkAPITrader."""

    def __init__(
        self,
        config: SparkConfig,
        *,
        sdk_bundle: Any | None = None,
        throttle_sec: float = 0.5,
    ) -> None:
        self.config = config
        self._sdk_bundle = sdk_bundle
        self.throttle_sec = max(0.0, throttle_sec)
        self.trader: Any = None
        self.login_accounts: list[dict[str, Any]] = []
        self._handler: Any = None
        self._lock = threading.Lock()
        self._wait_kind: str | None = None  # "connect" | "query"
        self._expected_index: str | None = None
        self._event = threading.Event()
        self._result: Any = None
        self._error: Exception | None = None
        self._rate_limited = False
        self._last_request_ts = 0.0
        self._connected = False
        self._logged_in = False

    @property
    def account(self) -> str:
        return self.config.account

    @property
    def sdk(self) -> Any:
        if self._sdk_bundle is None:
            self._sdk_bundle = load_yuanta_sdk(self.config.sdk_dir)
        return self._sdk_bundle

    def _on_response(
        self,
        int_mark: int,
        dw_index: int,
        str_index: str,
        obj_handle: Any,
        obj_value: Any,
    ) -> None:
        del obj_handle
        mark = int(int_mark)
        code = int(dw_index)
        idx = str(str_index or "").strip()

        with self._lock:
            if mark == 0:
                if code == 1 and self._wait_kind == "connect":
                    self._result = str(obj_value or "Connect")
                    self._event.set()
                elif code in (2, 3, 4, 5) and self._wait_kind is not None:
                    desc = DW_INDEX_DESCRIPTIONS.get(code, "系統連線異常")
                    self._error = SparkAPIError(
                        f"Yuanta system error (dwIndex={code}: {desc}): {obj_value}",
                        dw_index=code,
                        api_message=str(obj_value or ""),
                    )
                    self._event.set()
                return

            if mark == 1:
                if code in (13, 14):
                    self._rate_limited = True
                    desc = DW_INDEX_DESCRIPTIONS.get(code, "頻率限制或停權")
                    self._error = SparkAPIError(
                        f"Yuanta API safety stop (dwIndex={code}: {desc}): {obj_value}",
                        dw_index=code,
                        api_message=str(obj_value or ""),
                    )
                    self._event.set()
                    return

                if idx == "":
                    desc = DW_INDEX_DESCRIPTIONS.get(code, "查詢錯誤")
                    self._error = SparkAPIError(
                        f"Yuanta API error (dwIndex={code}: {desc}): {obj_value}",
                        dw_index=code,
                        api_message=str(obj_value or ""),
                    )
                    self._event.set()
                    return

                if self._wait_kind == "query" and idx == self._expected_index:
                    self._result = obj_value
                    self._event.set()

    def _begin_wait(self, wait_kind: str, expected_index: str | None = None) -> None:
        with self._lock:
            self._wait_kind = wait_kind
            self._expected_index = expected_index
            self._result = None
            self._error = None
            self._event.clear()

    def _await_result(self, label: str, timeout: float | None = None) -> Any:
        wait_sec = self.config.timeout_sec if timeout is None else timeout
        if not self._event.wait(wait_sec):
            with self._lock:
                self._wait_kind = None
                self._expected_index = None
            raise TimeoutError(f"Timed out after {wait_sec:.1f}s waiting for Yuanta response: {label}")
        with self._lock:
            err = self._error
            res = self._result
            self._wait_kind = None
            self._expected_index = None
        if err is not None:
            raise err
        return res

    def connect_and_login(self) -> None:
        sdk = self.sdk
        if self.config.log_dir is not None:
            self.config.log_dir.mkdir(parents=True, exist_ok=True)
            self.trader = sdk.YuantaSparkAPITrader(str(self.config.log_dir))
        else:
            self.trader = sdk.YuantaSparkAPITrader()

        self._handler = sdk.OnResponseEventHandler(self._on_response)
        self.trader.OnResponse += self._handler
        self.trader.SetLogType(sdk.enumLogType.COMMON)

        env_enum = (
            sdk.enumEnvironmentMode.PROD if self.config.env == "PROD" else sdk.enumEnvironmentMode.UAT
        )
        self._begin_wait("connect")
        self.trader.Open(env_enum)
        self._await_result(f"Open({self.config.env})")
        self._connected = True

        self._begin_wait("query", "Login")
        if self.config.login_mode == "pfx":
            self.trader.Login(
                str(self.config.cert_path),
                self.config.cert_password,
                self.config.account,
                self.config.password,
            )
        else:
            self.trader.Login(self.config.account, self.config.password)
        login_res = self._await_result("Login")

        status = getattr(login_res, "LoginStatus", None)
        msg_code = str(getattr(status, "MsgCode", "") or "").strip()
        msg_content = str(getattr(status, "MsgContent", "") or "").strip()
        count = int(getattr(status, "Count", 0) or 0)
        if msg_code not in ("0001", "00001") and count <= 0:
            raise SparkAPIError(
                f"Yuanta login failed (MsgCode={msg_code}): {msg_content}",
                api_message=msg_content,
            )

        accounts: list[dict[str, Any]] = []
        raw_list = getattr(login_res, "LoginList", None)
        if raw_list is not None:
            list_len = getattr(raw_list, "Count", None)
            n = int(list_len) if list_len is not None else len(raw_list)
            for i in range(n):
                item = raw_list[i]
                accounts.append(
                    {
                        "account": str(getattr(item, "Account", "")),
                        "name": str(getattr(item, "Name", "")),
                        "seller_no": safe_int(getattr(item, "SellerNo", 0)),
                    }
                )
        self.login_accounts = accounts
        self._logged_in = True
        self._last_request_ts = time.monotonic()

    def request(
        self,
        expected_index: str,
        call_fn: Callable[[Any], Any],
        *,
        timeout: float | None = None,
    ) -> Any:
        if expected_index in FORBIDDEN_WRITE_METHODS:
            raise SparkAPIError(f"Blocked forbidden write API: {expected_index}")
        if self._rate_limited:
            raise SparkAPIError(
                "Session halted due to prior Yuanta rate-limit/suspension response (dwIndex=13/14)."
            )
        if self.trader is None or not self._logged_in:
            raise SparkRuntimeError("SparkSession is not logged in.")

        if self.throttle_sec > 0:
            elapsed = time.monotonic() - self._last_request_ts
            if elapsed < self.throttle_sec:
                time.sleep(self.throttle_sec - elapsed)

        self._begin_wait("query", expected_index)
        call_fn(self.trader)
        self._last_request_ts = time.monotonic()
        return self._await_result(expected_index, timeout=timeout)

    def close(self) -> None:
        if self.trader is None:
            return
        try:
            self.trader.LogOut()
        except Exception:
            pass
        try:
            self.trader.Close()
        except Exception:
            pass
        try:
            self.trader.Dispose()
        except Exception:
            pass
        self._logged_in = False
        self._connected = False
        self.trader = None

    def __enter__(self) -> "SparkSession":
        try:
            self.connect_and_login()
            return self
        except Exception:
            self.close()
            raise

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Shared formatting & conversion helpers
# ---------------------------------------------------------------------------

def iter_dotnet_list(collection: Any) -> list[Any]:
    """Safely iterate a .NET List<T> (with .Count) or Python list/iterable."""
    if collection is None:
        return []
    count = getattr(collection, "Count", None)
    if count is not None:
        return [collection[i] for i in range(int(count))]
    return list(collection)


def safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def format_yuanta_date(obj: Any) -> str:
    if obj is None:
        return ""
    if hasattr(obj, "ushtYear"):
        return f"{int(obj.ushtYear):04d}/{int(obj.bytMon):02d}/{int(obj.bytDay):02d}"
    if hasattr(obj, "Year"):
        return f"{int(obj.Year):04d}/{int(obj.Month):02d}/{int(obj.Day):02d}"
    return str(obj)


def format_yuanta_time(obj: Any) -> str:
    if obj is None:
        return ""
    if hasattr(obj, "bytHour"):
        return (
            f"{int(obj.bytHour):02d}:{int(obj.bytMin):02d}:{int(obj.bytSec):02d}"
            f".{int(getattr(obj, 'ushtMSec', 0)):03d}"
        )
    if hasattr(obj, "Hour"):
        return (
            f"{int(obj.Hour):02d}:{int(obj.Minute):02d}:{int(obj.Second):02d}"
            f".{int(getattr(obj, 'Millisecond', 0)):03d}"
        )
    return str(obj)


def format_dotnet_datetime(obj: Any) -> str:
    if obj is None:
        return ""
    if hasattr(obj, "Year") and hasattr(obj, "Hour"):
        return (
            f"{int(obj.Year):04d}/{int(obj.Month):02d}/{int(obj.Day):02d} "
            f"{int(obj.Hour):02d}:{int(obj.Minute):02d}:{int(obj.Second):02d}"
        )
    return str(obj)


def format_markdown_table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> str:
    row_list = [[str(cell).replace("|", "\\|").replace("\n", " ") for cell in r] for r in rows]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for r in row_list:
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines)
