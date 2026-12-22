"""Pure-Python GAS metrics & row-level provenance engine.

Zero LLM calls, zero HTTP dependencies. Every metric carries exact source CSV
row IDs, numerator/denominator strings, formula text, and nearby excluded issues.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from typing import Optional

from backend.config import settings
from backend.models.domain import (
    CoacheeRecord,
    DataIssue,
    GoalRecord,
    IssueDisposition,
    ProvenanceTrace,
    SessionRecord,
    ValidDataset,
)
from backend.models.responses import (
    CoacheeSummaryBase,
    CohortSplitRow,
    CommitmentSummary,
    GasLevelDescriptor,
    GoalTrendPoint,
    SponsorCheckinSummary,
)

GAS_FORMULA_SUMMARY = (
    "Coachee GAS = equal-weighted mean of latest valid post-baseline session rating "
    "across eligible goals. Share at 0+ = count(exact GAS >= 0) / eligible coachees × 100."
)
BASELINE_HANDLING_RULE = (
    "Goals with zero valid post-baseline sessions are excluded from the latest-score mean "
    "and labeled explicitly (baseline ratings are never substituted as session progress). "
    "Same-date ties per goal pick the highest session_id (chronological sort ascending, latest [-1])."
)
ACTIVE_STATUS_RULE = (
    "A coachee is considered active on AS_OF_DATE when engagement_start <= AS_OF_DATE <= engagement_end."
)


@dataclass(frozen=True)
class GoalMetrics:
    goal: GoalRecord
    sessions: list[SessionRecord]
    latest_session: Optional[SessionRecord]
    latest_rating: Optional[int]
    delta_from_baseline: Optional[int]
    stagnation_detected: bool
    trace: ProvenanceTrace


@dataclass(frozen=True)
class CoacheeMetrics:
    coachee: CoacheeRecord
    summary: CoacheeSummaryBase
    goal_metrics: list[GoalMetrics]
    sessions: list[SessionRecord]
    escalation_flag: bool
    escalation_sessions: list[SessionRecord]
    sponsor_checkin: SponsorCheckinSummary
    gas_trace: ProvenanceTrace
    commitment_trace: ProvenanceTrace


def _is_active(coachee: CoacheeRecord, as_of_date: date) -> bool:
    return coachee.engagement_start <= as_of_date <= coachee.engagement_end


def _fmt_score(val: Optional[float]) -> str:
    if val is None:
        return "N/A"
    return f"{val:.2f}"


def _fmt_pct(val: Optional[float]) -> str:
    if val is None:
        return "N/A"
    return f"{val:.1f}%"


def _related_issues_for_coachee(dataset: ValidDataset, coachee_id: str) -> list[DataIssue]:
    return [i for i in dataset.issues if i.related_coachee_id == coachee_id]


def _related_issues_for_goal(dataset: ValidDataset, goal_id: str) -> list[DataIssue]:
    return [i for i in dataset.issues if i.related_goal_id == goal_id]


def build_goal_levels(goal: GoalRecord) -> list[GasLevelDescriptor]:
    return [
        GasLevelDescriptor(score=-2, label="-2 · Worse than today", description=goal.level_minus2),
        GasLevelDescriptor(score=-1, label="-1 · No change", description=goal.level_minus1),
        GasLevelDescriptor(score=0, label="0 · Expected", description=goal.level_0),
        GasLevelDescriptor(score=1, label="+1 · Better than expected", description=goal.level_plus1),
        GasLevelDescriptor(score=2, label="+2 · Best plausible", description=goal.level_plus2),
    ]


def build_goal_trend(sessions: list[SessionRecord]) -> list[GoalTrendPoint]:
    return [
        GoalTrendPoint(
            session_id=s.session_id,
            session_date=s.session_date,
            gas_rating=s.gas_rating,
            commitments_made=s.commitments_made,
            commitments_kept=s.commitments_kept,
            sponsor_checkin=s.sponsor_checkin,
            normalized=bool(s.notes_on_normalization),
        )
        for s in sessions
    ]


def _compute_stagnation(sessions: list[SessionRecord], window: int) -> bool:
    if len(sessions) < window:
        return False
    tail_ratings = {s.gas_rating for s in sessions[-window:]}
    return len(tail_ratings) == 1


def compute_coachee_metrics(dataset: ValidDataset) -> dict[str, CoacheeMetrics]:
    """Compute full deterministic metrics for every valid coachee."""
    sessions_by_goal: dict[str, list[SessionRecord]] = defaultdict(list)
    sessions_by_coachee: dict[str, list[SessionRecord]] = defaultdict(list)
    for s in dataset.sessions:
        sessions_by_goal[s.goal_id].append(s)
        sessions_by_coachee[s.coachee_id].append(s)

    goals_by_coachee: dict[str, list[GoalRecord]] = defaultdict(list)
    for g in dataset.goals.values():
        goals_by_coachee[g.coachee_id].append(g)

    results: dict[str, CoacheeMetrics] = {}

    for ce_id in sorted(dataset.coachees.keys()):
        ce = dataset.coachees[ce_id]
        ce_goals = sorted(goals_by_coachee[ce_id], key=lambda g: g.goal_id)
        ce_sessions = sorted(
            sessions_by_coachee[ce_id], key=lambda s: (s.session_date, s.session_id)
        )

        goal_metrics_list: list[GoalMetrics] = []
        eligible_latest_ratings: list[int] = []
        latest_session_ids_used: list[str] = []

        for g in ce_goals:
            g_sessions = sorted(
                sessions_by_goal[g.goal_id], key=lambda s: (s.session_date, s.session_id)
            )
            latest_s = g_sessions[-1] if g_sessions else None
            latest_r = latest_s.gas_rating if latest_s else None
            delta = (
                latest_r - g.baseline_rating
                if (latest_r is not None and g.baseline_rating is not None)
                else None
            )
            stagnated = _compute_stagnation(g_sessions, settings.stagnation_sessions)

            if latest_s is not None:
                eligible_latest_ratings.append(latest_r)  # type: ignore[arg-type]
                latest_session_ids_used.append(latest_s.session_id)

            g_trace = ProvenanceTrace(
                metric_key=f"goal_latest_{g.goal_id}",
                label=f"{g.goal_id} Latest GAS Rating",
                display_value=str(latest_r) if latest_r is not None else "N/A",
                formula="Latest valid chronological session rating (same-date tie-breaker: highest session_id).",
                numerator=f"{latest_s.session_id} ({latest_s.session_date.isoformat()}) -> {latest_r}"
                if latest_s
                else "No valid post-baseline sessions",
                denominator="1 latest valid session",
                source_files=["goals.csv", "sessions.csv"],
                included_record_ids=[g.goal_id] + [s.session_id for s in g_sessions],
                excluded_issues=_related_issues_for_goal(dataset, g.goal_id),
                handling_rule=BASELINE_HANDLING_RULE,
                as_of_date=dataset.as_of_date,
            )

            goal_metrics_list.append(
                GoalMetrics(
                    goal=g,
                    sessions=g_sessions,
                    latest_session=latest_s,
                    latest_rating=latest_r,
                    delta_from_baseline=delta,
                    stagnation_detected=stagnated,
                    trace=g_trace,
                )
            )

        # Full-precision coachee GAS mean (never divide by zero)
        if eligible_latest_ratings:
            exact_gas: Optional[float] = sum(eligible_latest_ratings) / len(
                eligible_latest_ratings
            )
            meets_zero: Optional[bool] = exact_gas >= 0.0
        else:
            exact_gas = None
            meets_zero = None

        # Commitments aggregation across valid sessions
        total_made = sum(s.commitments_made for s in ce_sessions)
        total_kept = sum(s.commitments_kept for s in ce_sessions)
        if total_made > 0:
            hit_ratio = total_kept / total_made
            hit_pct: Optional[float] = round(hit_ratio * 100.0, 2)
            below_threshold = hit_ratio < settings.commitment_threshold
            display_rate = f"{hit_ratio * 100.0:.1f}%"
        else:
            hit_pct = None
            below_threshold = False  # Never fire false positive when commitments_made == 0
            display_rate = "N/A"

        # Recency relative to AS_OF_DATE
        last_s_date = ce_sessions[-1].session_date if ce_sessions else None
        days_since = (
            (dataset.as_of_date - last_s_date).days if last_s_date is not None else None
        )

        # Escalations (Coach-only downstream!)
        esc_sessions = [s for s in ce_sessions if s.escalation_flag]
        esc_flag = bool(esc_sessions)

        # Sponsor check-in summary (non-sensitive)
        checkins_done = sum(1 for s in ce_sessions if s.sponsor_checkin)
        checkin_dates = [s.session_date for s in ce_sessions if s.sponsor_checkin]
        last_checkin = max(checkin_dates) if checkin_dates else None
        checkin_pct = (
            round((checkins_done / len(ce_sessions)) * 100.0, 1)
            if ce_sessions
            else None
        )
        if not ce_sessions:
            status_lbl = "No valid sessions"
        elif checkins_done == 0:
            status_lbl = "No sponsor check-ins recorded"
        elif last_checkin and (dataset.as_of_date - last_checkin).days <= 28:
            status_lbl = "On track (checked in within 28d)"
        else:
            status_lbl = "Due for check-in"

        sponsor_summary = SponsorCheckinSummary(
            total_valid_sessions=len(ce_sessions),
            checkins_completed=checkins_done,
            checkin_rate_pct=checkin_pct,
            last_checkin_date=last_checkin,
            status_label=status_lbl,
        )

        coach_rec = dataset.coaches.get(ce.coach_id)
        coach_name = coach_rec.coach_name if coach_rec else f"Unmatched ({ce.coach_id})"

        ce_issues = _related_issues_for_coachee(dataset, ce_id)

        gas_trace = ProvenanceTrace(
            metric_key=f"coachee_gas_{ce_id}",
            label=f"{ce_id} Mean GAS Score",
            display_value=_fmt_score(exact_gas),
            formula="Equal-weighted mean of each eligible goal's latest valid session GAS rating.",
            numerator=" + ".join(str(v) for v in eligible_latest_ratings)
            + f" = {sum(eligible_latest_ratings)}"
            if eligible_latest_ratings
            else "0",
            denominator=str(len(eligible_latest_ratings)),
            source_files=["coachees.csv", "goals.csv", "sessions.csv"],
            included_record_ids=[ce_id]
            + [gm.goal.goal_id for gm in goal_metrics_list if gm.latest_rating is not None]
            + latest_session_ids_used,
            excluded_issues=ce_issues,
            handling_rule=BASELINE_HANDLING_RULE,
            as_of_date=dataset.as_of_date,
        )

        comm_trace = ProvenanceTrace(
            metric_key=f"coachee_commitments_{ce_id}",
            label=f"{ce_id} Commitment Hit Rate",
            display_value=display_rate,
            formula="SUM(commitments_kept) / SUM(commitments_made) across valid sessions (N/A if made == 0).",
            numerator=f"{total_kept} commitments kept",
            denominator=f"{total_made} commitments made",
            source_files=["sessions.csv"],
            included_record_ids=[s.session_id for s in ce_sessions],
            excluded_issues=[i for i in ce_issues if i.file_name == "sessions.csv"],
            handling_rule="Blocked session rows (including kept > made) are excluded before summing.",
            as_of_date=dataset.as_of_date,
        )

        summary = CoacheeSummaryBase(
            coachee_id=ce.coachee_id,
            display_name=ce.display_name,
            bank=ce.bank,
            sub_sector=ce.sub_sector,
            location=ce.location,
            function=ce.function,
            role_type=ce.role_type,
            nationalisation_track=ce.nationalisation_track,
            coach_id=ce.coach_id,
            coach_name=coach_name,
            coach_matched=ce.coach_matched,
            sponsor_role=ce.sponsor_role,
            engagement_start=ce.engagement_start,
            engagement_end=ce.engagement_end,
            is_active=_is_active(ce, dataset.as_of_date),
            gas_score=round(exact_gas, 2) if exact_gas is not None else None,
            gas_score_display=_fmt_score(exact_gas),
            meets_zero_threshold=meets_zero,
            eligible_goal_count=len(eligible_latest_ratings),
            total_goal_count=len(ce_goals),
            last_session_date=last_s_date,
            days_since_last_session=days_since,
            commitments=CommitmentSummary(
                commitments_made=total_made,
                commitments_kept=total_kept,
                hit_rate_pct=hit_pct,
                display_rate=display_rate,
                below_threshold=below_threshold,
            ),
        )

        results[ce_id] = CoacheeMetrics(
            coachee=ce,
            summary=summary,
            goal_metrics=goal_metrics_list,
            sessions=ce_sessions,
            escalation_flag=esc_flag,
            escalation_sessions=esc_sessions,
            sponsor_checkin=sponsor_summary,
            gas_trace=gas_trace,
            commitment_trace=comm_trace,
        )

    return results


def compute_exact_gas_map(coachee_metrics: dict[str, CoacheeMetrics]) -> dict[str, Optional[float]]:
    """Compute full-precision GAS mean per coachee for exact threshold evaluation."""
    exact_map: dict[str, Optional[float]] = {}
    for cid, cm in coachee_metrics.items():
        vals = [gm.latest_rating for gm in cm.goal_metrics if gm.latest_rating is not None]
        exact_map[cid] = (sum(vals) / len(vals)) if vals else None
    return exact_map


def compute_portfolio_splits(
    dataset: ValidDataset,
    coachee_metrics: dict[str, CoacheeMetrics],
    field_name: str,
    label_prefix: str,
) -> list[CohortSplitRow]:
    """Compute comparative cohort split rows with exact sample sizes (n)."""
    exact_map = compute_exact_gas_map(coachee_metrics)
    groups: dict[str, list[str]] = defaultdict(list)
    for cid, cm in coachee_metrics.items():
        key = getattr(cm.coachee, field_name)
        groups[key].append(cid)

    rows: list[CohortSplitRow] = []
    for gname in sorted(groups.keys()):
        cids = sorted(groups[gname])
        eligible = [(cid, exact_map[cid]) for cid in cids if exact_map[cid] is not None]
        n = len(eligible)
        if n > 0:
            vals = [v for _, v in eligible if v is not None]
            mean_val: Optional[float] = sum(vals) / n
            zero_plus_count = sum(1 for v in vals if v >= 0.0)
            zero_plus_pct: Optional[float] = (zero_plus_count / n) * 100.0
        else:
            mean_val = None
            zero_plus_count = 0
            zero_plus_pct = None

        excluded = [
            i
            for i in dataset.issues
            if i.related_coachee_id in cids and i.disposition == IssueDisposition.BLOCKED
        ]
        trace = ProvenanceTrace(
            metric_key=f"split_{field_name}_{gname.lower().replace(' ', '_')}",
            label=f"{label_prefix}: {gname} (n={n})",
            display_value=_fmt_score(mean_val),
            formula="Mean of coachee exact GAS scores within cohort segment.",
            numerator=" + ".join(f"{exact_map[c]:.2f}" for c, _ in eligible)
            if eligible
            else "0",
            denominator=str(n),
            source_files=["coachees.csv", "goals.csv", "sessions.csv"],
            included_record_ids=cids,
            excluded_issues=excluded,
            handling_rule="Exact unrounded GAS values used for >= 0 threshold; sample size (n) shown explicitly.",
            as_of_date=dataset.as_of_date,
        )

        rows.append(
            CohortSplitRow(
                group_name=gname,
                n=n,
                mean_gas=round(mean_val, 2) if mean_val is not None else None,
                mean_gas_display=_fmt_score(mean_val),
                at_or_above_zero_count=zero_plus_count,
                at_or_above_zero_pct=round(zero_plus_pct, 1)
                if zero_plus_pct is not None
                else None,
                at_or_above_zero_display=_fmt_pct(zero_plus_pct),
                trace=trace,
            )
        )
    return rows
