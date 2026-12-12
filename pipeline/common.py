"""Shared helpers: paths, logging, retries, run state."""
from __future__ import annotations

import datetime as dt
import functools
import json
import logging
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8"))
DATA = ROOT / "data"
WORK = ROOT / "work"          # ephemeral, never committed
VIDEO = ROOT / "video"

DATA.mkdir(exist_ok=True)
WORK.mkdir(exist_ok=True)


def publish_tz() -> ZoneInfo:
    return ZoneInfo(CONFIG["channel"]["publish_timezone"])


def run_date() -> str:
    """The publish date this run produces for (date in the publish time zone)."""
    forced = os.environ.get("RUN_DATE")
    if forced:
        return forced
    return dt.datetime.now(publish_tz()).date().isoformat()


def run_dir() -> Path:
    d = WORK / run_date()
    d.mkdir(parents=True, exist_ok=True)
    return d


def setup_logging() -> logging.Logger:
    log_dir = DATA / "runs"
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H-%MZ")
    log_file = log_dir / f"{run_date()}_{stamp}.log"
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for h in (logging.StreamHandler(sys.stdout), logging.FileHandler(log_file, encoding="utf-8")):
        h.setFormatter(fmt)
        root.addHandler(h)
    os.environ["MONEYLAB_LOG_FILE"] = str(log_file)
    return logging.getLogger("moneylab")


log = logging.getLogger("moneylab")


class QualityStop(Exception):
    """Raised when a serious quality problem must block publishing."""


class TransientError(Exception):
    """Raised for errors worth retrying (network, 429, 5xx)."""


def retry(times: int = 3, base_delay: float = 5.0, on=(TransientError,)):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **kw):
            for attempt in range(1, times + 1):
                try:
                    return fn(*a, **kw)
                except on as exc:  # type: ignore[misc]
                    if attempt == times:
                        raise
                    wait = base_delay * (2 ** (attempt - 1))
                    log.warning("%s failed (%s), retry %d/%d in %.0fs", fn.__name__, exc, attempt, times, wait)
                    time.sleep(wait)
        return wrapper
    return deco


# ---------- persistent state (committed to the repo) ----------

HISTORY = DATA / "history.jsonl"


def read_history() -> list[dict]:
    if not HISTORY.exists():
        return []
    return [json.loads(l) for l in HISTORY.read_text(encoding="utf-8").splitlines() if l.strip()]


def history_for(date: str) -> dict | None:
    for row in reversed(read_history()):
        if row.get("date") == date:
            return row
    return None


def upsert_history(date: str, **fields) -> dict:
    rows = read_history()
    for row in rows:
        if row.get("date") == date:
            row.update(fields)
            break
    else:
        row = {"date": date, **fields}
        rows.append(row)
    HISTORY.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return row


def checkpoint_path() -> Path:
    return run_dir() / "checkpoint.json"


def load_checkpoint() -> dict:
    p = checkpoint_path()
    return json.loads(p.read_text()) if p.exists() else {}


def save_checkpoint(cp: dict) -> None:
    checkpoint_path().write_text(json.dumps(cp, indent=2, ensure_ascii=False))


def write_status(state: str, **extra) -> None:
    status = {
        "date": run_date(),
        "state": state,
        "updated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "github_run": os.environ.get("GITHUB_SERVER_URL", "") + "/" + os.environ.get("GITHUB_REPOSITORY", "")
        + "/actions/runs/" + os.environ.get("GITHUB_RUN_ID", "local"),
        **extra,
    }
    (DATA / "status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False))


def save_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
