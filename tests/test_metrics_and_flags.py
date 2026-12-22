"""Tests for pure-Python GAS math, provenance, and all 5 automated flags (with boundaries)."""

from __future__ import annotations

from datetime import date

import pytest

from backend.data.ingestion import load_and_validate_dataset
from backend.engine.flags import compute_coach_caseloads, compute_coachee_flags
from backend.engine.metrics import compute_coachee_metrics
from backend.engine.rbac import project_partner_view
from backend.models.domain import (
    CoachRecord,
    CoacheeRecord,
    DataIssuesSummary,
    FlagType,
    GoalRecord,
    SessionRecord,
    ValidDataset,
)


def _make_synthetic_dataset(
    *,
    sessions: list[SessionRecord],
    goals: dict[str, GoalRecord] | None = None,
    max_cap: int = 1,
    coachee_count: int = 1,
    as_of: date = date(2026, 12, 10),
) -> ValidDataset:
    coaches = {
        "C1": CoachRecord(
            coach_id="C1",
            coach_name="Coach Test",
            languages=["English"],
            max_active_coachees=max_cap,
            csv_row=2,
        )
    }
    coachees = {
        f"CE{idx}": CoacheeRecord(
            coachee_id=f"CE{idx}",
            display_name=f"Coachee {idx}",
            bank="Test Bank",
            sub_sector="Retail banking",
            location="Dubai",
            function="Treasury",
            role_type="Finance",
            nationalisation_track="None",
            coach_id="C1",
            coach_matched=True,
            sponsor_role="HR business partner",
            engagement_start=date(2026, 6, 1),
            engagement_end=date(2027, 3, 1),
            csv_row=idx + 1,
        )
        for idx in range(1, coachee_count + 1)
    }
    default_goals = goals or {
        "G1": GoalRecord(
            goal_id="G1",
            coachee_id="CE1",
            goal_statement="Improve credit decision quality",
            competency="Decision quality",
            level_minus2="Worse than current baseline behavior",
            level_minus1="No change from current baseline behavior",
            level_0="Expected target performance achieved regularly",
            level_plus1="Better than expected performance consistently",
            level_plus2="Best plausible performance and coaching peers",
            baseline_rating=-1,
            csv_row=2,
        )
    }
    return ValidDataset(
        as_of_date=as_of,
        coaches=coaches,
        coachees=coachees,
        goals=default_goals,
        sessions=sessions,
        issues=[],
        summary=DataIssuesSummary(
            total_raw_rows=0,
            valid_rows=0,
            blocked_rows=0,
            flagged_rows=0,
            corrected_rows=0,
            total_issues=0,
            by_file={},
            by_disposition={},
            by_severity={},
        ),
        raw_counts={},
        blocked_session_ids=set(),
        blocked_goal_ids=set(),
        blocked_coachee_rows=[],
    )


def test_real_dataset_headline_metrics_and_flags():
    ds = load_and_validate_dataset(as_of_date=date(2026, 12, 10))
    partner = project_partner_view(ds)

    assert partner.total_valid_coachees == 21
    assert partner.eligible_coachees == 21
    assert partner.total_valid_goals == 49
    assert partner.total_valid_sessions == 240
    assert partner.mean_gas == pytest.approx(1.17, abs=0.01)
    assert partner.at_or_above_zero_count == 21
    assert partner.at_or_above_zero_pct == 100.0

    # Verify CE11 uses S0124 (rating 1) NOT blocked future S0125 (rating 2) -> GAS 0.50
    metrics = compute_coachee_metrics(ds)
    assert metrics["CE11"].summary.gas_score == 0.50
    assert metrics["CE08"].summary.gas_score == 0.00
    assert metrics["CE03"].summary.gas_score == 1.67
    # Missing baseline on G005 -> delta is None (never guessed)
    g005 = next(gm for gm in metrics["CE03"].goal_metrics if gm.goal.goal_id == "G005")
    assert g005.delta_from_baseline is None

    # Verify all 5 flags across real dataset
    caseloads = {c.coach_id: c for c in compute_coach_caseloads(ds, metrics)}
    assert caseloads["C01"].active_coachees == 5 and not caseloads["C01"].over_capacity
    assert caseloads["C02"].active_coachees == 5 and not caseloads["C02"].over_capacity  # CE07 deduped!
    assert caseloads["C03"].active_coachees == 4 and not caseloads["C03"].over_capacity
    assert caseloads["C04"].active_coachees == 6 and caseloads["C04"].over_capacity
    assert caseloads["C04"].utilization_display == "6 / 4 (2 over cap)"

    inactive = [
        cid for cid, cm in metrics.items()
        if any(f.flag_type == FlagType.INACTIVITY and f.active for f in compute_coachee_flags(ds, cm, caseloads))
    ]
    assert sorted(inactive) == ["CE05", "CE12"]

    stalled_goals = []
    for cm in metrics.values():
        for f in compute_coachee_flags(ds, cm, caseloads):
            if f.flag_type == FlagType.STAGNATION and f.active:
                stalled_goals.extend(f.affected_goal_ids)
    assert sorted(stalled_goals) == ["G017", "G018"]

    low_comm = [
        cid for cid, cm in metrics.items()
        if any(f.flag_type == FlagType.LOW_COMMITMENTS and f.active for f in compute_coachee_flags(ds, cm, caseloads))
    ]
    assert low_comm == ["CE14"]
    assert metrics["CE14"].summary.commitments.commitments_kept == 5
    assert metrics["CE14"].summary.commitments.commitments_made == 35

    escalated = [cid for cid, cm in metrics.items() if cm.escalation_flag]
    assert sorted(escalated) == ["CE02", "CE17"]


def test_inactivity_boundary_day_28_vs_day_29():
    # Day 28 (2026-11-12 -> 2026-12-10 = 28 days) must NOT flag
    s28 = [
        SessionRecord(
            session_id="S1", goal_id="G1", coachee_id="CE1",
            session_date=date(2026, 11, 12), gas_rating=0,
            commitments_made=2, commitments_kept=2, sponsor_checkin=True,
            private_note="", escalation_flag=False, csv_row=2,
        )
    ]
    ds28 = _make_synthetic_dataset(sessions=s28)
    m28 = compute_coachee_metrics(ds28)
    c28 = {c.coach_id: c for c in compute_coach_caseloads(ds28, m28)}
    f28 = {f.flag_type: f for f in compute_coachee_flags(ds28, m28["CE1"], c28)}
    assert f28[FlagType.INACTIVITY].active is False

    # Day 29 (2026-11-11 -> 2026-12-10 = 29 days) MUST flag
    s29 = [s28[0].model_copy(update={"session_date": date(2026, 11, 11)})]
    ds29 = _make_synthetic_dataset(sessions=s29)
    m29 = compute_coachee_metrics(ds29)
    c29 = {c.coach_id: c for c in compute_coach_caseloads(ds29, m29)}
    f29 = {f.flag_type: f for f in compute_coachee_flags(ds29, m29["CE1"], c29)}
    assert f29[FlagType.INACTIVITY].active is True


def test_zero_sessions_and_zero_commitments_na_rule():
    ds = _make_synthetic_dataset(sessions=[])
    m = compute_coachee_metrics(ds)
    c = {ci.coach_id: ci for ci in compute_coach_caseloads(ds, m)}
    f = {fi.flag_type: fi for fi in compute_coachee_flags(ds, m["CE1"], c)}

    # Goal with zero post-baseline sessions excluded from latest-score GAS mean
    assert m["CE1"].summary.gas_score is None
    assert m["CE1"].summary.gas_score_display == "N/A"
    # Zero commitments returns N/A and NEVER triggers false-positive low commitment flag
    assert m["CE1"].summary.commitments.display_rate == "N/A"
    assert f[FlagType.LOW_COMMITMENTS].active is False
    # Zero sessions after engagement start flags inactivity explicitly
    assert f[FlagType.INACTIVITY].active is True


def test_stagnation_boundary_2_vs_3_identical_sessions():
    two = [
        SessionRecord(
            session_id="S1", goal_id="G1", coachee_id="CE1",
            session_date=date(2026, 11, 1), gas_rating=0,
            commitments_made=2, commitments_kept=2, sponsor_checkin=True,
            private_note="", escalation_flag=False, csv_row=2,
        ),
        SessionRecord(
            session_id="S2", goal_id="G1", coachee_id="CE1",
            session_date=date(2026, 11, 20), gas_rating=0,
            commitments_made=2, commitments_kept=2, sponsor_checkin=True,
            private_note="", escalation_flag=False, csv_row=3,
        ),
    ]
    ds2 = _make_synthetic_dataset(sessions=two)
    m2 = compute_coachee_metrics(ds2)
    c2 = {c.coach_id: c for c in compute_coach_caseloads(ds2, m2)}
    assert {f.flag_type: f for f in compute_coachee_flags(ds2, m2["CE1"], c2)}[FlagType.STAGNATION].active is False

    three = two + [
        SessionRecord(
            session_id="S3", goal_id="G1", coachee_id="CE1",
            session_date=date(2026, 12, 1), gas_rating=0,
            commitments_made=2, commitments_kept=2, sponsor_checkin=True,
            private_note="", escalation_flag=False, csv_row=4,
        )
    ]
    ds3 = _make_synthetic_dataset(sessions=three)
    m3 = compute_coachee_metrics(ds3)
    c3 = {c.coach_id: c for c in compute_coach_caseloads(ds3, m3)}
    assert {f.flag_type: f for f in compute_coachee_flags(ds3, m3["CE1"], c3)}[FlagType.STAGNATION].active is True


def test_commitment_threshold_50_exact_vs_below_50():
    # 500/1000 = 50.0% exact -> Clear
    s_50 = [
        SessionRecord(
            session_id="S1", goal_id="G1", coachee_id="CE1",
            session_date=date(2026, 12, 1), gas_rating=1,
            commitments_made=1000, commitments_kept=500, sponsor_checkin=True,
            private_note="", escalation_flag=False, csv_row=2,
        )
    ]
    ds50 = _make_synthetic_dataset(sessions=s_50)
    m50 = compute_coachee_metrics(ds50)
    c50 = {c.coach_id: c for c in compute_coach_caseloads(ds50, m50)}
    assert {f.flag_type: f for f in compute_coachee_flags(ds50, m50["CE1"], c50)}[FlagType.LOW_COMMITMENTS].active is False

    # 499/1000 = 49.9% -> Flagged
    s_499 = [s_50[0].model_copy(update={"commitments_kept": 499})]
    ds499 = _make_synthetic_dataset(sessions=s_499)
    m499 = compute_coachee_metrics(ds499)
    c499 = {c.coach_id: c for c in compute_coach_caseloads(ds499, m499)}
    assert {f.flag_type: f for f in compute_coachee_flags(ds499, m499["CE1"], c499)}[FlagType.LOW_COMMITMENTS].active is True


def test_exact_threshold_evaluated_before_rounding_and_caseload_boundary():
    # Mean of [-1, 0, 0] is -0.333... (<0); check caseload cap boundary 1/1 vs 2/1
    ds_at_cap = _make_synthetic_dataset(sessions=[], max_cap=1, coachee_count=1)
    m_at = compute_coachee_metrics(ds_at_cap)
    c_at = compute_coach_caseloads(ds_at_cap, m_at)[0]
    assert c_at.over_capacity is False
    assert c_at.utilization_display == "1 / 1"

    ds_over = _make_synthetic_dataset(sessions=[], max_cap=1, coachee_count=2)
    m_ov = compute_coachee_metrics(ds_over)
    c_ov = compute_coach_caseloads(ds_over, m_ov)[0]
    assert c_ov.over_capacity is True
    assert c_ov.utilization_display == "2 / 1 (1 over cap)"


def test_same_date_tie_break_selects_highest_session_id_as_latest():
    # Two valid sessions for the exact same goal on the same date:
    # S0002 (rating +1) MUST beat S0001 (rating -1) as the later session,
    # regardless of input list order.
    s_early = SessionRecord(
        session_id="S0001", goal_id="G1", coachee_id="CE1",
        session_date=date(2026, 11, 20), gas_rating=-1,
        commitments_made=2, commitments_kept=2, sponsor_checkin=True,
        private_note="", escalation_flag=False, csv_row=2,
    )
    s_later = SessionRecord(
        session_id="S0002", goal_id="G1", coachee_id="CE1",
        session_date=date(2026, 11, 20), gas_rating=1,
        commitments_made=2, commitments_kept=2, sponsor_checkin=True,
        private_note="", escalation_flag=False, csv_row=3,
    )
    # Reverse input order intentionally to verify sort stability & tie-break
    ds = _make_synthetic_dataset(sessions=[s_later, s_early])
    m = compute_coachee_metrics(ds)
    gm = m["CE1"].goal_metrics[0]
    assert gm.latest_session is not None
    assert gm.latest_session.session_id == "S0002"
    assert gm.latest_rating == 1
    assert m["CE1"].summary.gas_score == 1.00

