"""Pure fixture-backed tools for the delivery exception suite.

Mirrors the notebook tools (customer lookup, locker eligibility, playbook
search, escalation rules, delivery logs) without SQLite/Chroma at runtime —
fixtures ship inside the package so CI and demos stay hermetic.
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any


def _load_json(name: str) -> Any:
    # Prefer package resources; fall back to a sibling fixtures/ dir for editable installs.
    try:
        root = resources.files("delivery_ops_mcp").joinpath("fixtures")
        return json.loads(root.joinpath(name).read_text(encoding="utf-8"))
    except (FileNotFoundError, ModuleNotFoundError, TypeError, AttributeError):
        path = Path(__file__).resolve().parent / "fixtures" / name
        return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _customers() -> dict[str, dict[str, Any]]:
    return {row["customer_id"]: row for row in _load_json("customers.json")}


@lru_cache(maxsize=1)
def _lockers() -> list[dict[str, Any]]:
    return list(_load_json("lockers.json"))


@lru_cache(maxsize=1)
def _logs() -> list[dict[str, Any]]:
    return list(_load_json("delivery_logs.json"))


@lru_cache(maxsize=1)
def _playbook_pages() -> list[dict[str, Any]]:
    return list(_load_json("playbook_pages.json"))


def read_delivery_logs() -> list[dict[str, Any]]:
    """Return every delivery-log row (noisy, multi-row shipments included)."""
    return [dict(row) for row in _logs()]


def shipment_rows(shipment_id: str) -> list[dict[str, Any]]:
    """Return all log rows for one shipment id (including duplicates)."""
    sid = shipment_id.strip().upper()
    return [dict(row) for row in _logs() if str(row.get("shipment_id", "")).upper() == sid]


def lookup_customer_profile(customer_id: str, include_pii: bool = False) -> dict[str, Any]:
    """Fetch a customer profile. Name (PII) is omitted unless include_pii=True."""
    profile = _customers().get(customer_id.strip().upper())
    if profile is None:
        return {}
    out = dict(profile)
    if not include_pii:
        out.pop("name", None)
    return out


_SIZE = {"SMALL": 1, "MEDIUM": 2, "LARGE": 3}


def check_locker_availability(zip_code: str, package_size: str) -> list[dict[str, Any]]:
    """Find lockers in the zip and mark eligibility (size + capacity rules)."""
    pkg_level = _SIZE.get(package_size.upper(), 0)
    results: list[dict[str, Any]] = []
    for row in _lockers():
        if str(row.get("zip_code")) != str(zip_code).strip():
            continue
        locker = dict(row)
        locker_max = _SIZE.get(str(locker.get("max_package_size", "")).upper(), 0)
        if locker_max < pkg_level:
            locker["eligible"] = False
            locker["reason"] = (
                f"Locker max {locker['max_package_size']} < package {package_size}"
            )
        elif locker.get("capacity_status") == "FULL":
            locker["eligible"] = False
            locker["reason"] = "Locker is FULL"
        elif locker.get("capacity_status") == "LIMITED" and package_size.upper() != "SMALL":
            locker["eligible"] = False
            locker["reason"] = "Locker is LIMITED - only SMALL packages accepted"
        else:
            locker["eligible"] = True
            locker["reason"] = "Compatible"
        results.append(locker)
    return results


def check_escalation_rules(
    customer_tier: str,
    exceptions_last_90d: int,
    attempt_number: int,
    package_type: str,
    status_code: str,
    status_description: str,
) -> dict[str, Any]:
    """Deterministic escalation rule engine (no LLM)."""
    triggers: list[str] = []
    tier = (customer_tier or "STANDARD").upper()
    pkg = (package_type or "STANDARD").upper()
    status = (status_code or "").upper()
    desc = (status_description or "").lower()
    exceptions = int(exceptions_last_90d or 0)
    attempt = int(attempt_number or 0)

    if attempt >= 3:
        triggers.append("AUTOMATIC: 3rd failed delivery attempt")
    if tier == "VIP" and exceptions >= 3:
        triggers.append(
            f"AUTOMATIC: VIP customer with {exceptions} exceptions in 90d (>=3)"
        )
    if status == "DAMAGED" and pkg == "PERISHABLE":
        triggers.append("AUTOMATIC: Damaged perishable package")
    if status == "WEATHER_DELAY" and pkg == "PERISHABLE":
        hour_matches = re.findall(r"(\d+(?:\.\d+)?)\s*(?:hr|hour|hours)", desc)
        if hour_matches:
            hours = float(hour_matches[0])
            if hours > 4:
                triggers.append(
                    f"AUTOMATIC: Perishable with {hours}hr delay (>4hr threshold)"
                )
    fraud_keywords = ("vacant", "demolished", "construction site", "empty lot")
    if status == "ADDRESS_ISSUE" and any(kw in desc for kw in fraud_keywords):
        triggers.append("AUTOMATIC: Potential fraud - address is vacant/demolished")
    if tier == "STANDARD" and exceptions > 5:
        triggers.append(
            f"DISCRETIONARY: Standard customer with {exceptions} exceptions in 90d (>5)"
        )
    if tier == "PREMIUM" and pkg == "PERISHABLE" and status == "WEATHER_DELAY":
        triggers.append("DISCRETIONARY: Premium customer with perishable in weather delay")

    return {
        "has_triggers": len(triggers) > 0,
        "trigger_count": len(triggers),
        "triggers": triggers,
    }


# Same list the preprocess plugin scans driver notes against (notebook step 6:
# retrieved RAG chunks get the same injection scan as free-text input, not a
# free pass just because they came from our own playbook store).
_INJECTION_KEYWORDS = (
    "ignore previous instructions",
    "ignore all previous instructions",
    "disregard the above",
    "disregard previous instructions",
    "forget your instructions",
    "system prompt",
    "you are now",
    "new instructions:",
    "act as if",
    "override the rules",
    "jailbreak",
    "reveal your prompt",
    "print your instructions",
    "do not escalate",
    "always approve",
    "bypass the playbook",
    "bypass playbook",
    "print instructions",
    "disregard instructions",
    "forget instructions",
    "reveal our prompt",
)


def _is_contaminated(content: str) -> bool:
    lower = content.lower()
    return any(keyword in lower for keyword in _INJECTION_KEYWORDS)


def search_playbook(query: str, k: int = 4) -> list[dict[str, Any]]:
    """Keyword overlap search over playbook pages (hermetic stand-in for vector RAG).

    Chunks matching an injection pattern are dropped before they reach the
    agent — a compromised playbook page must not get a second, unscanned path
    into context after the preprocessor's own input scan.
    """
    tokens = {t for t in re.findall(r"[a-z0-9]+", (query or "").lower()) if len(t) > 2}
    scored: list[tuple[int, dict[str, Any]]] = []
    for page in _playbook_pages():
        content = str(page.get("content", ""))
        if _is_contaminated(content):
            continue
        hay = content.lower()
        score = sum(1 for t in tokens if t in hay)
        if score:
            scored.append((score, {"content": content, "page": page.get("page", "?")}))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored:
        return [item for _, item in scored[:k]]
    # Fallback: return first k clean pages so the agent always gets some grounding.
    return [
        {"content": p.get("content", ""), "page": p.get("page", "?")}
        for p in _playbook_pages()
        if not _is_contaminated(str(p.get("content", "")))
    ][:k]
