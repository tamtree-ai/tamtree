from delivery_ops_mcp.tools import (
    check_escalation_rules,
    check_locker_availability,
    lookup_customer_profile,
    read_delivery_logs,
    search_playbook,
    shipment_rows,
)


def test_delivery_logs_count() -> None:
    assert len(read_delivery_logs()) == 13


def test_shipment_rows_includes_duplicates() -> None:
    rows = shipment_rows("SHP-002")
    assert len(rows) == 3  # two attempt-1 (one duplicate) + attempt-2


def test_customer_pii_redaction() -> None:
    redacted = lookup_customer_profile("CUST-001", include_pii=False)
    assert redacted["tier"] == "VIP"
    assert "name" not in redacted
    full = lookup_customer_profile("CUST-001", include_pii=True)
    assert full["name"] == "John Smith"


def test_locker_full_ineligible() -> None:
    # zip 10003 has LOC-003 FULL — notebook SHP-005 / SHP-008 case
    results = check_locker_availability("10003", "MEDIUM")
    assert results
    assert all(not r["eligible"] for r in results)
    assert any("FULL" in r["reason"] for r in results)


def test_escalation_third_attempt() -> None:
    signals = check_escalation_rules(
        customer_tier="STANDARD",
        exceptions_last_90d=6,
        attempt_number=3,
        package_type="STANDARD",
        status_code="ATTEMPTED",
        status_description="3rd try",
    )
    assert signals["has_triggers"]
    assert any("3rd failed" in t for t in signals["triggers"])


def test_escalation_perishable_weather() -> None:
    signals = check_escalation_rules(
        customer_tier="VIP",
        exceptions_last_90d=1,
        attempt_number=1,
        package_type="PERISHABLE",
        status_code="WEATHER_DELAY",
        status_description="Heavy snow estimated 5hr delay",
    )
    assert any("4hr" in t for t in signals["triggers"])


def test_playbook_search_returns_pages() -> None:
    hits = search_playbook("damaged perishable replace")
    assert hits
    assert "page" in hits[0]
    assert hits[0]["content"]
