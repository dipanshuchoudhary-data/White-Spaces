"""Automated coaching flags and pre-session brief facts.

Thresholds are read from `backend.config.settings`.
"""

from __future__ import annotations

from backend.config import settings
from backend.engine.metrics import ACTIVE_STATUS_RULE, CoacheeMetrics
from backend.models.domain import FlagType, IssueDisposition, ProvenanceTrace, ValidDataset
from backend.models.responses import (
    AutomatedFlagItem,
    CoachCaseloadItem,
    PreSessionBriefFacts,
)


def compute_coach_caseloads(
    dataset: ValidDataset,
    coachee_metrics: dict[str, CoacheeMetrics],
) -> list[CoachCaseloadItem]:
    """Count active coachees assigned to each valid coach vs max_active_coachees."""
    items: list[CoachCaseloadItem] = []

    for coach_id in sorted(dataset.coaches.keys()):
        coach = dataset.coaches[coach_id]
        assigned_active = [
            cm.coachee.coachee_id
            for cm in coachee_metrics.values()
            if cm.coachee.coach_id == coach_id and cm.summary.is_active
        ]
        count = len(assigned_active)
        cap = coach.max_active_coachees
        over_cap = count > cap
        over_by = max(0, count - cap)
        util_pct = round((count / cap) * 100.0, 1) if cap > 0 else 0.0
        util_display = (
            f"{count} / {cap} ({over_by} over cap)" if over_cap else f"{count} / {cap}"
        )

        # Surface duplicate coachee blocks associated with this coach (e.g., CE07 for C02)
        related_blocked = [
            i
            for i in dataset.issues
            if i.file_name == "coachees.csv"
            and i.disposition == IssueDisposition.BLOCKED
            and i.related_coachee_id in assigned_active
        ]

        trace = ProvenanceTrace(
            metric_key=f"coach_caseload_{coach_id}",
            label=f"{coach.coach_name} ({coach_id}) Caseload",
            display_value=util_display,
            formula="active_coachees > max_active_coachees",
            numerator=f"{count} active assigned coachees",
            denominator=f"{cap} maximum capacity",
            source_files=["coaches.csv", "coachees.csv"],
            included_record_ids=sorted(assigned_active),
            excluded_issues=related_blocked,
            handling_rule=ACTIVE_STATUS_RULE,
            as_of_date=dataset.as_of_date,
        )

        items.append(
            CoachCaseloadItem(
                coach_id=coach_id,
                coach_name=coach.coach_name,
                languages=coach.languages,
                active_coachees=count,
                max_active_coachees=cap,
                over_capacity=over_cap,
                over_by=over_by,
                utilization_display=util_display,
                utilization_pct=util_pct,
                trace=trace,
            )
        )

    return items


def compute_coachee_flags(
    dataset: ValidDataset,
    cm: CoacheeMetrics,
    caseload_by_coach: dict[str, CoachCaseloadItem],
) -> list[AutomatedFlagItem]:
    """Evaluate all 5 automated flags deterministically for a single coachee."""
    ce_id = cm.coachee.coachee_id
    flags: list[AutomatedFlagItem] = []

    # Flag 1: No session in > INACTIVITY_DAYS (28)
    if cm.summary.last_session_date is None:
        inactivity_active = cm.coachee.engagement_start <= dataset.as_of_date
        inactivity_detail = (
            f"Zero valid sessions recorded after engagement start "
            f"({cm.coachee.engagement_start.isoformat()})."
        )
        inactivity_num = "0 valid sessions"
    else:
        gap = cm.summary.days_since_last_session or 0
        inactivity_active = gap > settings.inactivity_days
        inactivity_detail = (
            f"Last valid session on {cm.summary.last_session_date.isoformat()} "
            f"({gap} days ago; threshold > {settings.inactivity_days} days)."
        )
        inactivity_num = f"{gap} days since last valid session"

    flags.append(
        AutomatedFlagItem(
            flag_type=FlagType.INACTIVITY,
            label=f"No session in {settings.inactivity_days} days",
            active=inactivity_active,
            severity="Amber" if inactivity_active else "Ok",
            detail=inactivity_detail,
            trace=ProvenanceTrace(
                metric_key=f"flag_inactivity_{ce_id}",
                label=f"{ce_id} Inactivity Check",
                display_value="Flagged" if inactivity_active else "Clear",
                formula=f"(AS_OF_DATE - latest_valid_session_date).days > {settings.inactivity_days}",
                numerator=inactivity_num,
                denominator=f"{settings.inactivity_days} day threshold",
                source_files=["coachees.csv", "sessions.csv"],
                included_record_ids=[cm.sessions[-1].session_id] if cm.sessions else [ce_id],
                excluded_issues=[
                    i for i in dataset.issues if i.related_coachee_id == ce_id and i.file_name == "sessions.csv"
                ],
                handling_rule="Blocked/future sessions cannot reset the inactivity timer.",
                as_of_date=dataset.as_of_date,
            ),
        )
    )

    # Flag 2: No rating change over last STAGNATION_SESSIONS (3) per goal
    stalled_details: list[str] = []
    stalled_goal_ids: list[str] = []
    for gm in cm.goal_metrics:
        if gm.stagnation_detected:
            val = gm.sessions[-1].gas_rating
            stalled_goal_ids.append(gm.goal.goal_id)
            stalled_details.append(
                f"{gm.goal.goal_id} flat at {val} across last {settings.stagnation_sessions} valid sessions"
            )
    stag_active = bool(stalled_goal_ids)
    flags.append(
        AutomatedFlagItem(
            flag_type=FlagType.STAGNATION,
            label=f"No rating change ({settings.stagnation_sessions} sessions)",
            active=stag_active,
            severity="Amber" if stag_active else "Ok",
            detail="; ".join(stalled_details)
            if stag_active
            else f"No goal shows {settings.stagnation_sessions} identical consecutive latest ratings.",
            affected_goal_ids=stalled_goal_ids,
            trace=ProvenanceTrace(
                metric_key=f"flag_stagnation_{ce_id}",
                label=f"{ce_id} Stagnation Check",
                display_value="Flagged" if stag_active else "Clear",
                formula=(
                    f"Per goal: valid_sessions >= {settings.stagnation_sessions} AND "
                    f"len(set(last {settings.stagnation_sessions} ratings)) == 1"
                ),
                numerator=f"{len(stalled_goal_ids)} stalled goal(s)",
                denominator=f"{len(cm.goal_metrics)} valid goal(s)",
                source_files=["goals.csv", "sessions.csv"],
                included_record_ids=stalled_goal_ids or [gm.goal.goal_id for gm in cm.goal_metrics],
                excluded_issues=[
                    i
                    for i in dataset.issues
                    if i.related_coachee_id == ce_id and i.file_name == "sessions.csv"
                ],
                handling_rule="Blocked session rows are excluded before checking consecutive ratings.",
                as_of_date=dataset.as_of_date,
            ),
        )
    )

    # Flag 3: Fewer than COMMITMENT_THRESHOLD (50%) of commitments kept
    comm = cm.summary.commitments
    pct_threshold = int(round(settings.commitment_threshold * 100))
    if comm.commitments_made == 0:
        comm_detail = "No commitments recorded (N/A — flag suppressed to avoid false positive)."
    else:
        comm_detail = (
            f"{comm.commitments_kept} / {comm.commitments_made} kept ({comm.display_rate}; "
            f"threshold < {pct_threshold}%)."
        )
    flags.append(
        AutomatedFlagItem(
            flag_type=FlagType.LOW_COMMITMENTS,
            label=f"Fewer than {pct_threshold}% commitments kept",
            active=comm.below_threshold,
            severity="Amber" if comm.below_threshold else "Ok",
            detail=comm_detail,
            trace=cm.commitment_trace,
        )
    )

    # Flag 4: Escalation flag set (Coach-only visibility downstream!)
    esc_ids = [s.session_id for s in cm.escalation_sessions]
    flags.append(
        AutomatedFlagItem(
            flag_type=FlagType.ESCALATION,
            label="Escalation flag set",
            active=cm.escalation_flag,
            severity="Crimson" if cm.escalation_flag else "Ok",
            detail=(
                f"{settings.escalation_alert_text} (session(s): {', '.join(esc_ids)})."
                if cm.escalation_flag
                else "No wellbeing escalation indicator active."
            ),
            trace=ProvenanceTrace(
                metric_key=f"flag_escalation_{ce_id}",
                label=f"{ce_id} Escalation Check (Coach-only)",
                display_value="Active" if cm.escalation_flag else "Clear",
                formula="Any valid session row with normalized escalation_flag == 'Y'.",
                numerator=f"{len(esc_ids)} flagged session(s)",
                denominator=f"{len(cm.sessions)} valid session(s)",
                source_files=["sessions.csv"],
                included_record_ids=esc_ids or [s.session_id for s in cm.sessions],
                excluded_issues=[
                    i
                    for i in dataset.issues
                    if i.related_coachee_id == ce_id and i.field == "escalation_flag"
                ],
                handling_rule="Non-canonical tokens like 'yes' normalize to 'Y' so alerts are never missed.",
                as_of_date=dataset.as_of_date,
            ),
        )
    )

    # Flag 5: Coach above maximum caseload
    coach_item = caseload_by_coach.get(cm.coachee.coach_id)
    if coach_item is None:
        flags.append(
            AutomatedFlagItem(
                flag_type=FlagType.OVER_CAPACITY,
                label="Coach above max caseload",
                active=False,
                severity="Amber",
                detail=(
                    f"Assigned coach '{cm.coachee.coach_id}' not found in coaches.csv — "
                    "cannot evaluate caseload cap."
                ),
                trace=ProvenanceTrace(
                    metric_key=f"flag_caseload_{ce_id}",
                    label=f"{ce_id} Coach Caseload Check",
                    display_value="Unmatched Coach",
                    formula="Requires valid coach record in coaches.csv",
                    numerator=cm.coachee.coach_id,
                    denominator="N/A",
                    source_files=["coachees.csv", "coaches.csv"],
                    included_record_ids=[ce_id],
                    excluded_issues=[
                        i
                        for i in dataset.issues
                        if i.related_coachee_id == ce_id and i.field == "coach_id"
                    ],
                    handling_rule="Orphan coach references are flagged and never fabricated.",
                    as_of_date=dataset.as_of_date,
                ),
            )
        )
    else:
        flags.append(
            AutomatedFlagItem(
                flag_type=FlagType.OVER_CAPACITY,
                label="Coach above max caseload",
                active=coach_item.over_capacity,
                severity="Amber" if coach_item.over_capacity else "Ok",
                detail=(
                    f"{coach_item.coach_name} ({coach_item.coach_id}): {coach_item.utilization_display}."
                ),
                trace=coach_item.trace,
            )
        )

    return flags


def build_presession_brief_facts(
    dataset: ValidDataset,
    cm: CoacheeMetrics,
    flags: list[AutomatedFlagItem],
) -> PreSessionBriefFacts:
    """Deterministic 60-second pre-session brief facts computed strictly in Python."""
    stalled_goals = [
        f"{gm.goal.goal_id}: {gm.goal.competency} (flat at {gm.sessions[-1].gas_rating})"
        for gm in cm.goal_metrics
        if gm.stagnation_detected
    ]
    active_labels = [f.label for f in flags if f.active]

    if cm.escalation_flag:
        ai_allowed = False
        block_reason = (
            "AI prep framing is hard-blocked because a wellbeing escalation flag is active "
            "for this coachee (ICF AI ethics guardrail)."
        )
    else:
        ai_allowed = True
        block_reason = None

    return PreSessionBriefFacts(
        coachee_id=cm.coachee.coachee_id,
        display_name=cm.coachee.display_name,
        as_of_date=dataset.as_of_date,
        days_since_last_session=cm.summary.days_since_last_session,
        last_session_date=cm.summary.last_session_date,
        commitment_ratio_display=(
            f"{cm.summary.commitments.commitments_kept}/{cm.summary.commitments.commitments_made} "
            f"({cm.summary.commitments.display_rate})"
            if cm.summary.commitments.commitments_made > 0
            else "N/A (0 made)"
        ),
        commitment_rate_pct=cm.summary.commitments.hit_rate_pct,
        stalled_goals=stalled_goals,
        active_flag_labels=active_labels,
        recent_sponsor_checkin=cm.sponsor_checkin.status_label,
        last_sponsor_checkin_date=cm.sponsor_checkin.last_checkin_date,
        current_gas_display=cm.summary.gas_score_display,
        ai_prep_allowed=ai_allowed,
        ai_prep_block_reason=block_reason,
    )
