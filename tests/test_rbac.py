"""Backend RBAC & privacy tests verifying serialized JSON strips forbidden fields."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)

FORBIDDEN_KEYS = {
    "private_note",
    "session_notes",
    "escalation_flag",
    "escalation_alert",
    "escalation_session_ids",
}
FORBIDDEN_SUBSTRINGS = (
    "private coach note",
    "wellbeing concern",
    "refer under the wellbeing protocol",
)


def _assert_no_sensitive_leak(payload: dict | list, role_label: str) -> None:
    def walk(node):
        if isinstance(node, dict):
            for k, v in node.items():
                assert k not in FORBIDDEN_KEYS, f"Forbidden key '{k}' leaked in {role_label} JSON"
                walk(v)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    serialized_low = json.dumps(payload).lower()
    for term in FORBIDDEN_SUBSTRINGS:
        assert term not in serialized_low, f"Forbidden text '{term}' leaked in {role_label} JSON"


def test_sponsor_and_coachee_never_receive_notes_or_escalations_even_for_flagged_coachees():
    # Test specifically on escalated coachees CE02 (normalized yes->Y) and CE17 (canonical Y)
    for coachee_id in ("CE02", "CE17", "CE01"):
        sponsor_res = client.get(f"/api/roles/sponsor/{coachee_id}")
        assert sponsor_res.status_code == 200
        sponsor_data = sponsor_res.json()
        assert sponsor_data["privacy_shield_active"] is True
        # Ensure forbidden keys are absent from the entire JSON (including shield metadata)
        for k in FORBIDDEN_KEYS:
            assert k not in sponsor_data
        # Check all data sub-objects (excluding the explanatory privacy banner text) for zero leaks
        sponsor_data_only = {
            k: v
            for k, v in sponsor_data.items()
            if k not in ("privacy_shield_message", "stripped_field_categories")
        }
        _assert_no_sensitive_leak(sponsor_data_only, f"sponsor/{coachee_id}")

        coachee_res = client.get(f"/api/roles/coachee/{coachee_id}")
        assert coachee_res.status_code == 200
        _assert_no_sensitive_leak(coachee_res.json(), f"coachee/{coachee_id}")


def test_partner_never_receives_notes_or_escalations():
    res = client.get("/api/roles/partner")
    assert res.status_code == 200
    data = res.json()
    _assert_no_sensitive_leak(data, "partner")
    # Ensure escalation flag aggregate is not exposed to Partner either
    flag_types = {f["flag_type"] for f in data["non_sensitive_flag_counts"]}
    assert "escalation_flag_set" not in flag_types


def test_coach_receives_exact_wellbeing_banner_for_ce02_and_ce17():
    # C01 has CE02 (normalized escalation_flag 'yes' -> 'Y')
    c01_res = client.get("/api/roles/coach?coach_id=C01")
    assert c01_res.status_code == 200
    c01_caseload = {item["coachee"]["coachee_id"]: item for item in c01_res.json()["caseload"]}
    assert c01_caseload["CE02"]["escalation_flag"] is True
    assert c01_caseload["CE02"]["escalation_alert"] == "Refer under the wellbeing protocol"
    assert c01_caseload["CE02"]["brief_facts"]["ai_prep_allowed"] is False

    # C04 has CE17 (canonical escalation_flag 'Y' + wellbeing concern note)
    c04_res = client.get("/api/roles/coach?coach_id=C04")
    assert c04_res.status_code == 200
    c04_caseload = {item["coachee"]["coachee_id"]: item for item in c04_res.json()["caseload"]}
    assert c04_caseload["CE17"]["escalation_flag"] is True
    assert c04_caseload["CE17"]["escalation_alert"] == "Refer under the wellbeing protocol"
    assert c04_caseload["CE17"]["brief_facts"]["ai_prep_allowed"] is False

    # Non-escalated CE01 must NOT show escalation alert
    assert c01_caseload["CE01"]["escalation_flag"] is False
    assert c01_caseload["CE01"]["escalation_alert"] is None
    assert c01_caseload["CE01"]["brief_facts"]["ai_prep_allowed"] is True
