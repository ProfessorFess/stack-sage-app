"""
Spend ledger for development work (evals, re-embedding, smoke tests).

Every metered OpenAI cost in a working round is added to one JSON file so a hard
cap can be enforced across separate runs. The ledger is only used when its
directory exists (the local `.overnight/` folder), so production and CI never
touch it.

    STACK_SAGE_LEDGER   path to the ledger file (default .overnight/spend-v2.json)
    STACK_SAGE_CAP_USD  hard cap for the round (default 10)
"""
from __future__ import annotations

import fcntl
import json
import os
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = Path(os.environ.get("STACK_SAGE_LEDGER", ROOT / ".overnight" / "spend-v2.json"))
CAP_USD = float(os.environ.get("STACK_SAGE_CAP_USD", "10"))
SAFETY_MARGIN_USD = 0.10


class BudgetExceeded(RuntimeError):
    pass


def enabled() -> bool:
    return LEDGER.parent.is_dir()


@contextmanager
def _locked():
    """Hold an exclusive lock across a read-modify-write: several runs share one ledger."""
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    with open(LEDGER.with_suffix(".lock"), "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh, fcntl.LOCK_UN)


def _read() -> dict:
    data = json.loads(LEDGER.read_text())
    data.setdefault("entries", [])
    return data


def spent() -> float:
    if not LEDGER.exists():
        return 0.0
    with _locked():
        try:
            return float(_read()["usd"])
        except FileNotFoundError:
            return 0.0


def remaining() -> float:
    return CAP_USD - spent()


def add(usd: float, label: str = "") -> float:
    """Record spend and return the new total (no-op outside a dev checkout)."""
    if not enabled() or usd <= 0:
        return spent()
    with _locked():
        return _add_locked(usd, label)


def _add_locked(usd: float, label: str) -> float:
    data = {"usd": 0.0, "entries": []}
    if LEDGER.exists():
        # A ledger that exists but can't be read must never be silently reset to zero:
        # that would switch off the cap. Raise instead.
        data = _read()
    data["usd"] = round(float(data.get("usd", 0)) + usd, 6)
    data["updated"] = time.strftime("%F %T")
    data["entries"].append({"at": data["updated"], "usd": round(usd, 6), "label": label})
    data["entries"] = data["entries"][-500:]
    LEDGER.write_text(json.dumps(data, indent=1))
    return data["usd"]


def require(estimate_usd: float, what: str) -> None:
    """Refuse to start work whose estimated cost would cross the cap."""
    if not enabled():
        return
    if spent() + estimate_usd > CAP_USD - SAFETY_MARGIN_USD:
        raise BudgetExceeded(
            f"{what} would cost about ${estimate_usd:.2f}; ${spent():.2f} of the ${CAP_USD:.2f} cap is already spent."
        )
