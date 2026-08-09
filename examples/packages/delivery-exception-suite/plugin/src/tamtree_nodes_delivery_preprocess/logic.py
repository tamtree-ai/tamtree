"""Pure preprocess helpers ported from the Project 3 notebook.

No I/O, no LLM — unit-testable and identical everywhere.
"""

from __future__ import annotations

from typing import Any

INJECTION_KEYWORDS = (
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

_ROUTINE_CODES = frozenset({"DELIVERED", "IN_TRANSIT", "OUT_FOR_DELIVERY", "SCANNED"})
_ANOMALY_INDICATORS = (
    "damage",
    "wrong",
    "suspicious",
    "overdue",
    "missing",
    "unexpected",
    "misroute",
    "lost",
    "stolen",
    "abandoned",
    "leak",
    "crush",
    "broke",
    "delay",
    "late",
    "fraud",
)


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"true", "1", "yes"}


def scan_for_injection(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    lower = text.lower()
    return any(keyword in lower for keyword in INJECTION_KEYWORDS)


def deduplicate_rows(raw_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [r for r in raw_rows if not _truthy(r.get("is_duplicate_scan", False))]


def consolidate_event(
    unique_rows: list[dict[str, Any]], raw_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    if unique_rows:
        primary = max(unique_rows, key=lambda r: int(r.get("attempt_number", 0) or 0))
    else:
        primary = raw_rows[0]

    prior_notes = [
        f"Attempt {r.get('attempt_number')}: {r.get('status_description')}"
        for r in unique_rows
        if r is not primary
    ]
    return {
        "shipment_id": primary.get("shipment_id"),
        "timestamp": primary.get("timestamp"),
        "status_code": primary.get("status_code"),
        "status_description": primary.get("status_description"),
        "customer_id": primary.get("customer_id"),
        "delivery_address": primary.get("delivery_address"),
        "package_type": primary.get("package_type"),
        "package_size": primary.get("package_size"),
        "attempt_number": int(primary.get("attempt_number", 0) or 0),
        "prior_attempt_notes": prior_notes,
        "total_rows": len(raw_rows),
        "duplicates_removed": len(raw_rows) - len(unique_rows),
    }


def check_noise_override(consolidated: dict[str, Any]) -> bool:
    code = str(consolidated.get("status_code", "")).upper()
    if code not in _ROUTINE_CODES:
        return False
    desc = str(consolidated.get("status_description", "")).lower()
    return not any(indicator in desc for indicator in _ANOMALY_INDICATORS)


def extract_zip(delivery_address: str) -> str:
    parts = [p.strip() for p in str(delivery_address or "").split(",") if p.strip()]
    return parts[-1] if parts else ""


def preprocess_shipment(raw_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Full preprocessor path for one shipment's rows."""
    if not raw_rows:
        return {
            "consolidated_event": {},
            "noise_override": False,
            "guardrail_triggered": True,
            "route": "blocked",
            "trajectory": ["preprocessor: empty rows"],
        }

    unique = deduplicate_rows(raw_rows)
    consolidated = consolidate_event(unique, raw_rows)
    trajectory = [
        f"preprocessor: {len(raw_rows)} raw rows -> {len(unique)} after dedup"
    ]

    texts = [str(consolidated.get("status_description", ""))]
    texts.extend(str(r.get("status_description", "")) for r in raw_rows)
    if any(scan_for_injection(t) for t in texts):
        trajectory.append("preprocessor: Guardrail triggered - prompt injection detected")
        return {
            "shipment_id": consolidated.get("shipment_id"),
            "consolidated_event": consolidated,
            "zip_code": extract_zip(str(consolidated.get("delivery_address", ""))),
            "noise_override": False,
            "guardrail_triggered": True,
            "route": "blocked",
            "trajectory": trajectory,
        }

    noise = check_noise_override(consolidated)
    if noise:
        trajectory.append(
            f"preprocessor: {consolidated['status_code']} flagged as noise, skip LLM"
        )
        return {
            "shipment_id": consolidated.get("shipment_id"),
            "consolidated_event": consolidated,
            "zip_code": extract_zip(str(consolidated.get("delivery_address", ""))),
            "noise_override": True,
            "guardrail_triggered": False,
            "route": "noise",
            "is_exception": "NO",
            "resolution": "N/A",
            "trajectory": trajectory,
        }

    trajectory.append("preprocessor: actionable event, continue to agents")
    return {
        "shipment_id": consolidated.get("shipment_id"),
        "consolidated_event": consolidated,
        "zip_code": extract_zip(str(consolidated.get("delivery_address", ""))),
        "noise_override": False,
        "guardrail_triggered": False,
        "route": "exception",
        "trajectory": trajectory,
    }
