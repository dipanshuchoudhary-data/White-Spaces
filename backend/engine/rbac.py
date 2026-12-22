"""Backend RBAC projection service.

Strictly maps internal domain metrics to separate Pydantic v2 role schemas so
forbidden fields (`private_note`, `escalation_flag`, `escalation_alert`,
wellbeing details) are physically absent from Coachee, Sponsor, and Partner JSON.
"""

from __future__ import annotations

from typing import Optional

from backend.config import settings
from backend.engine.flags import (
    build_presession_brief_facts,
    compute_coach_caseloads,
    compute_coachee_flags,
)
from backend.engine.metrics import (
    BASELINE_HANDLING_RULE,
    GAS_FORMULA_SUMMARY,
    CoacheeMetrics,
    build_goal_levels,
    build_goal_trend,
    compute_coachee_metrics,
    compute_exact_gas_map,
    compute_portfolio_splits,
)
from backend.models.domain import FlagType, ProvenanceTrace, ValidDataset
from backend.models.responses import (
    CoachCoacheeDetail,
    CoacheeDirectoryItem,
    CoacheeRoleResponse,
    CoachGoalView,
    CoachRoleResponse,
    CoachSessionDetail,
    PartnerFlagAggregate,
    PartnerRoleResponse,
    PublicGoalView,
    SponsorRoleResponse,
)


def _to_public_goal(gm) -> PublicGoalView:
    """Project a GoalMetrics object with zero private note or escalation fields."""
    return PublicGoalView(
        goal_id=gm.goal.goal_id,
        coachee_id=gm.goal.coachee_id,
        goal_statement=gm.goal.goal_statement,
        competency=gm.goal.competency,
        levels=build_goal_levels(gm.goal),
        baseline_rating=gm.goal.baseline_rating,
        latest_rating=gm.latest_rating,
        latest_session_date=gm.latest_session.session_date if gm.latest_session else None,
        delta_from_baseline=gm.delta_from_baseline,
        valid_session_count=len(gm.sessions),
        has_post_baseline_sessions=bool(gm.sessions),
        stagnation_detected=gm.stagnation_detected,
        trend=build_goal_trend(gm.sessions),
        trace=gm.trace,
    )


def _to_coach_goal(gm) -> CoachGoalView:
    """Project a GoalMetrics object for Coach including notes & escalation flag."""
    notes = [
        CoachSessionDetail(
            session_id=s.session_id,
            goal_id=s.goal_id,
            session_date=s.session_date,
            gas_rating=s.gas_rating,
            commitments_made=s.commitments_made,
            commitments_kept=s.commitments_kept,
            sponsor_checkin=s.sponsor_checkin,
            private_note=s.private_note,
            escalation_flag=s.escalation_flag,
            notes_on_normalization=s.notes_on_normalization,
        )
        for s in gm.sessions
    ]
    return CoachGoalView(
        goal_id=gm.goal.goal_id,
        coachee_id=gm.goal.coachee_id,
        goal_statement=gm.goal.goal_statement,
        competency=gm.goal.competency,
        levels=build_goal_levels(gm.goal),
        baseline_rating=gm.goal.baseline_rating,
        latest_rating=gm.latest_rating,
        latest_session_date=gm.latest_session.session_date if gm.latest_session else None,
        delta_from_baseline=gm.delta_from_baseline,
        valid_session_count=len(gm.sessions),
        has_post_baseline_sessions=bool(gm.sessions),
        stagnation_detected=gm.stagnation_detected,
        trend=build_goal_trend(gm.sessions),
        trace=gm.trace,
        session_notes=notes,
    )


def _build_coach_coachee_detail(
    dataset: ValidDataset,
    cm: CoacheeMetrics,
    caseload_by_coach: dict,
) -> CoachCoacheeDetail:
    flags = compute_coachee_flags(dataset, cm, caseload_by_coach)
    brief = build_presession_brief_facts(dataset, cm, flags)
    return CoachCoacheeDetail(
        coachee=cm.summary,
        escalation_flag=cm.escalation_flag,
        escalation_alert=settings.escalation_alert_text if cm.escalation_flag else None,
        escalation_session_ids=[s.session_id for s in cm.escalation_sessions],
        goals=[_to_coach_goal(gm) for gm in cm.goal_metrics],
        flags=flags,
        brief_facts=brief,
        gas_trace=cm.gas_trace,
        commitment_trace=cm.commitment_trace,
    )


def build_directory(dataset: ValidDataset) -> list[CoacheeDirectoryItem]:
    metrics = compute_coachee_metrics(dataset)
    return [
        CoacheeDirectoryItem(
            coachee_id=cm.summary.coachee_id,
            display_name=cm.summary.display_name,
            bank=cm.summary.bank,
            location=cm.summary.location,
            role_type=cm.summary.role_type,
            nationalisation_track=cm.summary.nationalisation_track,
            coach_id=cm.summary.coach_id,
            coach_name=cm.summary.coach_name,
            coach_matched=cm.summary.coach_matched,
            gas_score_display=cm.summary.gas_score_display,
        )
        for cm in metrics.values()
    ]


def project_coachee_view(
    dataset: ValidDataset, coachee_id: str
) -> Optional[CoacheeRoleResponse]:
    metrics = compute_coachee_metrics(dataset)
    cm = metrics.get(coachee_id)
    if cm is None:
        return None
    # Strip any escalation-field metadata from trace issues for non-coach roles
    return CoacheeRoleResponse(
        as_of_date=dataset.as_of_date,
        coachee=cm.summary,
        goals=[_to_public_goal(gm) for gm in cm.goal_metrics],
        gas_trace=_sanitize_trace_for_public(cm.gas_trace),
        commitment_trace=_sanitize_trace_for_public(cm.commitment_trace),
    )


def _sanitize_trace_for_public(trace: ProvenanceTrace) -> ProvenanceTrace:
    """Ensure trace metadata attached to non-coach views never leaks escalation text/flags."""
    safe_issues = [
        i
        for i in trace.excluded_issues
        if "escalation" not in i.field.lower()
        and "wellbeing" not in i.reason.lower()
        and "wellbeing" not in i.metric_impact.lower()
        and "escalation" not in i.metric_impact.lower()
    ]
    return trace.model_copy(update={"excluded_issues": safe_issues})


def project_sponsor_view(
    dataset: ValidDataset, coachee_id: str
) -> Optional[SponsorRoleResponse]:
    metrics = compute_coachee_metrics(dataset)
    cm = metrics.get(coachee_id)
    if cm is None:
        return None
    safe_goals = []
    for gm in cm.goal_metrics:
        g_view = _to_public_goal(gm)
        safe_goals.append(
            g_view.model_copy(update={"trace": _sanitize_trace_for_public(g_view.trace)})
        )
    return SponsorRoleResponse(
        as_of_date=dataset.as_of_date,
        coachee=cm.summary,
        goals=safe_goals,
        sponsor_checkin=cm.sponsor_checkin,
        gas_trace=_sanitize_trace_for_public(cm.gas_trace),
        commitment_trace=_sanitize_trace_for_public(cm.commitment_trace),
    )


def project_coach_view(
    dataset: ValidDataset, coach_id: Optional[str] = None
) -> CoachRoleResponse:
    metrics = compute_coachee_metrics(dataset)
    caseload_items = compute_coach_caseloads(dataset, metrics)
    caseload_by_coach = {c.coach_id: c for c in caseload_items}

    selected_id = (
        coach_id
        if (coach_id and coach_id in dataset.coaches)
        else sorted(dataset.coaches.keys())[0]
    )

    all_details = [
        _build_coach_coachee_detail(dataset, cm, caseload_by_coach)
        for cm in metrics.values()
    ]
    assigned = [d for d in all_details if d.coachee.coach_id == selected_id]
    unassigned = [d for d in all_details if not d.coachee.coach_matched]

    flag_counts = {
        FlagType.INACTIVITY.value: sum(
            1
            for d in all_details
            if any(f.flag_type == FlagType.INACTIVITY and f.active for f in d.flags)
        ),
        FlagType.STAGNATION.value: sum(
            1
            for d in all_details
            if any(f.flag_type == FlagType.STAGNATION and f.active for f in d.flags)
        ),
        FlagType.LOW_COMMITMENTS.value: sum(
            1
            for d in all_details
            if any(f.flag_type == FlagType.LOW_COMMITMENTS and f.active for f in d.flags)
        ),
        FlagType.ESCALATION.value: sum(1 for d in all_details if d.escalation_flag),
        FlagType.OVER_CAPACITY.value: sum(1 for c in caseload_items if c.over_capacity),
    }

    return CoachRoleResponse(
        as_of_date=dataset.as_of_date,
        coaches=caseload_items,
        selected_coach_id=selected_id,
        caseload=assigned,
        unassigned_coachees=unassigned,
        portfolio_flag_counts=flag_counts,
    )


def project_partner_view(dataset: ValidDataset) -> PartnerRoleResponse:
    """Portfolio-wide executive outcomes. ZERO private notes or escalation data."""
    metrics = compute_coachee_metrics(dataset)
    exact_map = compute_exact_gas_map(metrics)
    caseload_items = compute_coach_caseloads(dataset, metrics)
    caseload_by_coach = {c.coach_id: c for c in caseload_items}

    eligible_cids = sorted(cid for cid, v in exact_map.items() if v is not None)
    eligible_vals = [exact_map[cid] for cid in eligible_cids if exact_map[cid] is not None]
    n_elig = len(eligible_vals)

    if n_elig > 0:
        mean_gas: Optional[float] = sum(eligible_vals) / n_elig
        zero_plus_count = sum(1 for v in eligible_vals if v >= 0.0)
        zero_plus_pct: Optional[float] = (zero_plus_count / n_elig) * 100.0
    else:
        mean_gas = None
        zero_plus_count = 0
        zero_plus_pct = None

    total_made = sum(cm.summary.commitments.commitments_made for cm in metrics.values())
    total_kept = sum(cm.summary.commitments.commitments_kept for cm in metrics.values())
    if total_made > 0:
        comm_pct: Optional[float] = round((total_kept / total_made) * 100.0, 1)
        comm_display = f"{comm_pct:.1f}%"
    else:
        comm_pct = None
        comm_display = "N/A"

    # Compute ONLY non-sensitive aggregate flag counts (NO escalation count/details!)
    inact_ids: list[str] = []
    stag_goal_ids: list[str] = []
    low_comm_ids: list[str] = []
    over_cap_coaches = [c.coach_id for c in caseload_items if c.over_capacity]

    for cid, cm in metrics.items():
        c_flags = compute_coachee_flags(dataset, cm, caseload_by_coach)
        for f in c_flags:
            if f.flag_type == FlagType.INACTIVITY and f.active:
                inact_ids.append(cid)
            elif f.flag_type == FlagType.STAGNATION and f.active:
                stag_goal_ids.extend(f.affected_goal_ids)
            elif f.flag_type == FlagType.LOW_COMMITMENTS and f.active:
                low_comm_ids.append(cid)

    non_sensitive_flags = [
        PartnerFlagAggregate(
            flag_type=FlagType.INACTIVITY.value,
            label=f"No session > {settings.inactivity_days} days",
            count=len(inact_ids),
            description="Active coachees past the 28-day session cadence threshold.",
            trace=ProvenanceTrace(
                metric_key="partner_flag_inactivity",
                label="Portfolio Inactivity Count",
                display_value=str(len(inact_ids)),
                formula=f"Count of valid coachees with days since last valid session > {settings.inactivity_days}.",
                numerator=f"{len(inact_ids)} coachee(s)",
                denominator=f"{len(metrics)} valid coachees",
                source_files=["coachees.csv", "sessions.csv"],
                included_record_ids=sorted(inact_ids),
                handling_rule="Blocked/future sessions do not reset inactivity.",
                as_of_date=dataset.as_of_date,
            ),
        ),
        PartnerFlagAggregate(
            flag_type=FlagType.STAGNATION.value,
            label=f"Stalled goals ({settings.stagnation_sessions} flat ratings)",
            count=len(stag_goal_ids),
            description="Goals whose latest 3 valid consecutive session ratings are identical.",
            trace=ProvenanceTrace(
                metric_key="partner_flag_stagnation",
                label="Portfolio Stalled Goals Count",
                display_value=str(len(stag_goal_ids)),
                formula=f"Count of valid goals with last {settings.stagnation_sessions} chronological ratings identical.",
                numerator=f"{len(stag_goal_ids)} goal(s)",
                denominator=f"{len(dataset.goals)} valid goals",
                source_files=["goals.csv", "sessions.csv"],
                included_record_ids=sorted(stag_goal_ids),
                handling_rule="Evaluated per goal after blocking corrupt sessions.",
                as_of_date=dataset.as_of_date,
            ),
        ),
        PartnerFlagAggregate(
            flag_type=FlagType.LOW_COMMITMENTS.value,
            label=f"Commitments < {int(round(settings.commitment_threshold * 100))}%",
            count=len(low_comm_ids),
            description="Coachees whose kept/made commitment ratio is below 50% (N/A suppressed).",
            trace=ProvenanceTrace(
                metric_key="partner_flag_commitments",
                label="Portfolio Low Commitment Count",
                display_value=str(len(low_comm_ids)),
                formula="Count of coachees with commitments_made > 0 AND kept/made < 0.50.",
                numerator=f"{len(low_comm_ids)} coachee(s)",
                denominator=f"{len(metrics)} valid coachees",
                source_files=["sessions.csv"],
                included_record_ids=sorted(low_comm_ids),
                handling_rule="Zero-commitment rows return N/A and never trigger a false positive.",
                as_of_date=dataset.as_of_date,
            ),
        ),
        PartnerFlagAggregate(
            flag_type=FlagType.OVER_CAPACITY.value,
            label="Coaches over caseload cap",
            count=len(over_cap_coaches),
            description="Valid coaches whose active assigned coachees exceed max_active_coachees.",
            trace=ProvenanceTrace(
                metric_key="partner_flag_over_capacity",
                label="Portfolio Over-Capacity Coaches",
                display_value=str(len(over_cap_coaches)),
                formula="Count of valid coaches where active_coachees > max_active_coachees.",
                numerator=f"{len(over_cap_coaches)} coach(es)",
                denominator=f"{len(dataset.coaches)} valid coaches",
                source_files=["coaches.csv", "coachees.csv"],
                included_record_ids=sorted(over_cap_coaches),
                handling_rule="Duplicate coachee rows deduplicated prior to count.",
                as_of_date=dataset.as_of_date,
            ),
        ),
    ]

    gas_trace = _sanitize_trace_for_public(
        ProvenanceTrace(
            metric_key="partner_mean_gas",
            label="Portfolio Mean GAS Score",
            display_value=f"{mean_gas:.2f}" if mean_gas is not None else "N/A",
            formula="Equal-weighted mean of each eligible coachee's exact GAS score.",
            numerator=" + ".join(f"{v:.2f}" for v in eligible_vals) if eligible_vals else "0",
            denominator=str(n_elig),
            source_files=["coachees.csv", "goals.csv", "sessions.csv"],
            included_record_ids=eligible_cids,
            excluded_issues=dataset.issues,
            handling_rule=BASELINE_HANDLING_RULE,
            as_of_date=dataset.as_of_date,
        )
    )

    zero_plus_trace = _sanitize_trace_for_public(
        ProvenanceTrace(
            metric_key="partner_share_zero_plus",
            label="Share of Coachees at GAS >= 0",
            display_value=f"{zero_plus_pct:.1f}%" if zero_plus_pct is not None else "N/A",
            formula="count(exact_coachee_GAS >= 0) / eligible_coachees × 100",
            numerator=str(zero_plus_count),
            denominator=str(n_elig),
            source_files=["coachees.csv", "goals.csv", "sessions.csv"],
            included_record_ids=eligible_cids,
            excluded_issues=dataset.issues,
            handling_rule="Threshold >= 0 evaluated on exact unrounded score before rounding for display.",
            as_of_date=dataset.as_of_date,
        )
    )

    commitment_trace = _sanitize_trace_for_public(
        ProvenanceTrace(
            metric_key="partner_commitment_rate",
            label="Portfolio Commitment Hit Rate",
            display_value=comm_display,
            formula="SUM(commitments_kept) / SUM(commitments_made) across valid sessions (N/A if made == 0).",
            numerator=f"{total_kept} commitments kept",
            denominator=f"{total_made} commitments made",
            source_files=["sessions.csv"],
            included_record_ids=[s.session_id for s in dataset.sessions],
            excluded_issues=[i for i in dataset.issues if i.file_name == "sessions.csv"],
            handling_rule="Blocked session rows (including kept > made) are excluded before summing.",
            as_of_date=dataset.as_of_date,
        )
    )

    scope_trace = _sanitize_trace_for_public(
        ProvenanceTrace(
            metric_key="partner_valid_scope",
            label="Portfolio Valid Data Scope",
            display_value=f"{len(metrics)} coachees",
            formula="Raw CSV rows minus blocked duplicate, orphan, out-of-range, and out-of-window rows.",
            numerator=(
                f"{dataset.summary.valid_rows} valid rows "
                f"({len(dataset.coaches)} coaches, {len(metrics)} coachees, "
                f"{len(dataset.goals)} goals, {len(dataset.sessions)} sessions)"
            ),
            denominator=f"{dataset.summary.total_raw_rows} total raw rows",
            source_files=["coaches.csv", "coachees.csv", "goals.csv", "sessions.csv"],
            included_record_ids=eligible_cids,
            excluded_issues=dataset.issues,
            handling_rule=(
                f"{dataset.summary.blocked_rows} blocked row(s) excluded; "
                "flagged and corrected rows retained transparently."
            ),
            as_of_date=dataset.as_of_date,
        )
    )

    return PartnerRoleResponse(
        as_of_date=dataset.as_of_date,
        total_valid_coachees=len(metrics),
        eligible_coachees=n_elig,
        total_valid_goals=len(dataset.goals),
        total_valid_sessions=len(dataset.sessions),
        mean_gas=round(mean_gas, 2) if mean_gas is not None else None,
        mean_gas_display=f"{mean_gas:.2f}" if mean_gas is not None else "N/A",
        at_or_above_zero_count=zero_plus_count,
        at_or_above_zero_pct=round(zero_plus_pct, 1) if zero_plus_pct is not None else None,
        at_or_above_zero_display=f"{zero_plus_pct:.1f}%" if zero_plus_pct is not None else "N/A",
        overall_commitment_rate_display=comm_display,
        overall_commitment_rate_pct=comm_pct,
        gas_formula_card={
            "formula": GAS_FORMULA_SUMMARY,
            "baseline_rule": BASELINE_HANDLING_RULE,
            "scale": f"{settings.gas_min} (worse than today) to +{settings.gas_max} (best plausible); 0 = expected outcome",
            "valid_counts": (
                f"{len(metrics)} valid coachees · {len(dataset.goals)} valid goals · "
                f"{len(dataset.sessions)} valid sessions ({dataset.summary.blocked_rows} blocked rows excluded)"
            ),
        },
        gas_trace=gas_trace,
        share_zero_plus_trace=zero_plus_trace,
        commitment_trace=commitment_trace,
        scope_trace=scope_trace,
        role_type_splits=compute_portfolio_splits(dataset, metrics, "role_type", "Role Type"),
        nationalisation_splits=compute_portfolio_splits(
            dataset, metrics, "nationalisation_track", "Nationalisation Track"
        ),
        location_splits=compute_portfolio_splits(dataset, metrics, "location", "Location"),
        coach_capacity=caseload_items,
        non_sensitive_flag_counts=non_sensitive_flags,
        coachee_outcomes=[cm.summary for cm in metrics.values()],
    )
