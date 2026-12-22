"""Tests verifying every planted defect across the 4 raw CSV files is caught and logged."""

from __future__ import annotations

from datetime import date

from backend.data.ingestion import load_and_validate_dataset
from backend.models.domain import IssueDisposition


def test_raw_counts_and_valid_counts():
    ds = load_and_validate_dataset(as_of_date=date(2026, 12, 10))
    assert ds.raw_counts == {
        "coaches.csv": 4,
        "coachees.csv": 22,
        "goals.csv": 50,
        "sessions.csv": 245,
    }
    assert len(ds.coaches) == 4
    assert len(ds.coachees) == 21  # CE07 duplicate blocked
    assert len(ds.goals) == 49  # G050 orphan blocked
    assert len(ds.sessions) == 240  # S0023, S0058, S0092, S0125, S0161 blocked
    assert ds.summary.total_raw_rows == 321
    assert ds.summary.valid_rows == 314
    assert ds.summary.blocked_rows == 7


def test_every_planted_csv_error_detected_with_exact_disposition():
    ds = load_and_validate_dataset(as_of_date=date(2026, 12, 10))
    index = {(i.file_name, i.csv_row, i.record_id): i for i in ds.issues}

    # 1. Orphan coach C05 on CE21 (line 22) -> Flagged
    ce21 = index[("coachees.csv", 22, "CE21")]
    assert ce21.disposition == IssueDisposition.FLAGGED
    assert ce21.field == "coach_id"
    assert ce21.raw_value == "C05"
    assert "CE21" in ds.coachees
    assert ds.coachees["CE21"].coach_matched is False

    # 2. Duplicate CE07 (line 23) -> Blocked
    ce07_dup = index[("coachees.csv", 23, "CE07")]
    assert ce07_dup.disposition == IssueDisposition.BLOCKED
    assert 23 in ds.blocked_coachee_rows

    # 3. Missing baseline_rating on G005 (line 6) -> Flagged
    g005 = index[("goals.csv", 6, "G005")]
    assert g005.disposition == IssueDisposition.FLAGGED
    assert g005.field == "baseline_rating"
    assert ds.goals["G005"].baseline_rating is None

    # 4. Orphan goal G050 (line 51) -> Blocked (+ secondary terse descriptor Flag)
    g050_issues = [i for i in ds.issues if i.file_name == "goals.csv" and i.csv_row == 51 and i.record_id == "G050"]
    assert len(g050_issues) == 2
    disps = {i.disposition for i in g050_issues}
    assert disps == {IssueDisposition.BLOCKED, IssueDisposition.FLAGGED}
    assert "G050" in ds.blocked_goal_ids
    assert "G050" not in ds.goals

    # 5. Non-canonical escalation_flag 'yes' on S0014 (line 15) -> Corrected with note
    s0014 = index[("sessions.csv", 15, "S0014")]
    assert s0014.disposition == IssueDisposition.CORRECTED
    assert s0014.raw_value == "yes"
    assert s0014.normalized_value == "Y"
    s0014_rec = next(s for s in ds.sessions if s.session_id == "S0014")
    assert s0014_rec.escalation_flag is True

    # 6. Out-of-range gas_rating=3 on S0023 (line 24) -> Blocked
    s0023 = index[("sessions.csv", 24, "S0023")]
    assert s0023.disposition == IssueDisposition.BLOCKED
    assert s0023.raw_value == "3"
    assert "S0023" in ds.blocked_session_ids

    # 7. Missing gas_rating on S0058 (line 59) -> Blocked
    s0058 = index[("sessions.csv", 59, "S0058")]
    assert s0058.disposition == IssueDisposition.BLOCKED
    assert "S0058" in ds.blocked_session_ids

    # 8. commitments_kept (5) > commitments_made (3) on S0092 (line 93) -> Blocked
    s0092 = index[("sessions.csv", 93, "S0092")]
    assert s0092.disposition == IssueDisposition.BLOCKED
    assert "S0092" in ds.blocked_session_ids

    # 9. Future session date 2026-12-18 on S0125 (line 126) -> Blocked
    s0125 = index[("sessions.csv", 126, "S0125")]
    assert s0125.disposition == IssueDisposition.BLOCKED
    assert s0125.raw_value == "2026-12-18"
    assert "S0125" in ds.blocked_session_ids

    # 10. Pre-engagement session date 2026-06-26 on S0161 (line 162) -> Blocked
    s0161 = index[("sessions.csv", 162, "S0161")]
    assert s0161.disposition == IssueDisposition.BLOCKED
    assert s0161.raw_value == "2026-06-26"
    assert "S0161" in ds.blocked_session_ids

    # 11. Non-ISO date 22/09/2026 on S0212 (line 213) -> Corrected with note
    s0212 = index[("sessions.csv", 213, "S0212")]
    assert s0212.disposition == IssueDisposition.CORRECTED
    assert s0212.raw_value == "22/09/2026"
    assert s0212.normalized_value == "2026-09-22"
    s0212_rec = next(s for s in ds.sessions if s.session_id == "S0212")
    assert s0212_rec.session_date == date(2026, 9, 22)

    # Total logged issues = 12 (11 defective rows, 2 notes on G050)
    assert ds.summary.total_issues == 12
    assert ds.summary.flagged_rows == 3  # CE21, G005, G050 terse descriptors
    assert ds.summary.corrected_rows == 2  # S0014, S0212


def test_valid_escalation_s0190_is_kept_and_not_marked_as_data_error():
    ds = load_and_validate_dataset(as_of_date=date(2026, 12, 10))
    s0190 = next(s for s in ds.sessions if s.session_id == "S0190")
    assert s0190.escalation_flag is True
    assert not any(i.record_id == "S0190" for i in ds.issues)
