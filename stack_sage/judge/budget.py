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

import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LEDGER = Path(os.environ.get("STACK_SAGE_LEDGER", ROOT / ".overnight" / "spend-v2.json"))
CAP_USD = float(os.environ.get("STACK_SAGE_CAP_USD", "10"))
SAFETY_MARGIN_USD = 0.10


class BudgetExceeded(RuntimeError):
    pass


def enabled() -> bool:
    return LEDGER.parent.is_dir()


def spent() -> float:
    try:
        return float(json.loads(LEDGER.read_text())["usd"])
    except Exception:
        return 0.0


def remaining() -> float:
    return CAP_USD - spent()


def add(usd: float, label: str = "") -> float:
    """Record spend and return the new total (no-op outside a dev checkout)."""
    if not enabled() or usd <= 0:
        return spent()
    data = {"usd": 0.0, "entries": []}
    try:
        data = json.loads(LEDGER.read_text())
        data.setdefault("entries", [])
    except Exception:
        pass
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
