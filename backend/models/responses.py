"""Strict role-specific Pydantic v2 API response schemas.

Privacy is enforced structurally at the serialization layer:
- Coachee, Sponsor, and Partner schemas DO NOT contain `private_note`,
  `escalation_flag`, `escalation_alert`, or wellbeing text fields at all.
- Only Coach schemas expose `private_note`, `escalation_flag`, and the
  wellbeing referral banner.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from backend.models.domain import (
    DataIssue,
    DataIssuesSummary,
    FlagType,
    ProvenanceTrace,
    Role,
)


class AppMetaResponse(BaseModel):
    as_of_date: date
    inactivity_days: int
    stagnation_sessions: int
    commitment_threshold: float
    gas_min: int
    gas_max: int
    ai_enabled: bool
    ai_key_configured: bool
    openrouter_model: str
    openrouter_base_url: str
    ai_max_iterations: int
    gas_formula_summary: str
    baseline_handling_rule: str
    active_status_rule: str
    escalation_alert_text_note: str


class GasLevelDescriptor(BaseModel):
    score: int
    label: str
    description: str


class GoalTrendPoint(BaseModel):
    session_id: str
    session_date: date
    gas_rating: int
    commitments_made: int
    commitments_kept: int
    sponsor_checkin: bool
    normalized: bool = False


class PublicGoalView(BaseModel):
    """Goal view safe for Coachee, Sponsor, and Partner (no private notes/escalations)."""

    model_config = ConfigDict(extra="forbid")

    goal_id: str
    coachee_id: str
    goal_statement: str
    competency: str
    levels: list[GasLevelDescriptor]
    baseline_rating: Optional[int]
    latest_rating: Optional[int]
    latest_session_date: Optional[date]
    delta_from_baseline: Optional[int]
    valid_session_count: int
    has_post_baseline_sessions: bool
    stagnation_detected: bool
    trend: list[GoalTrendPoint]
    trace: ProvenanceTrace


class CoachGoalView(PublicGoalView):
    """Goal view for Coach (includes per-session private note placeholders & escalation)."""

    model_config = ConfigDict(extra="forbid")

    session_notes: list[CoachSessionDetail] = Field(default_factory=list)


class CoachSessionDetail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    goal_id: str
    session_date: date
    gas_rating: int
    commitments_made: int
    commitments_kept: int
    sponsor_checkin: bool
    private_note: str
    escalation_flag: bool
    notes_on_normalization: list[str] = Field(default_factory=list)


CoachGoalView.model_rebuild()


class CommitmentSummary(BaseModel):
    commitments_made: int
    commitments_kept: int
    hit_rate_pct: Optional[float]
    display_rate: str
    below_threshold: bool


class CoacheeSummaryBase(BaseModel):
    coachee_id: str
    display_name: str
    bank: str
    sub_sector: str
    location: str
    function: str
    role_type: str
    nationalisation_track: str
    coach_id: str
    coach_name: str
    coach_matched: bool
    sponsor_role: str
    engagement_start: date
    engagement_end: date
    is_active: bool
    gas_score: Optional[float]
    gas_score_display: str
    meets_zero_threshold: Optional[bool]
    eligible_goal_count: int
    total_goal_count: int
    last_session_date: Optional[date]
    days_since_last_session: Optional[int]
    commitments: CommitmentSummary


class CoacheeDirectoryItem(BaseModel):
    """Non-sensitive selector item returned for dropdowns across roles."""

    model_config = ConfigDict(extra="forbid")

    coachee_id: str
    display_name: str
    bank: str
    location: str
    role_type: str
    nationalisation_track: str
    coach_id: str
    coach_name: str
    coach_matched: bool
    gas_score_display: str


class CoacheeRoleResponse(BaseModel):
    """Strict response for Role = Coachee. Physically omits private notes & escalations."""

    model_config = ConfigDict(extra="forbid")

    role: Role = Role.COACHEE
    as_of_date: date
    coachee: CoacheeSummaryBase
    goals: list[PublicGoalView]
    gas_trace: ProvenanceTrace
    commitment_trace: ProvenanceTrace


class SponsorCheckinSummary(BaseModel):
    total_valid_sessions: int
    checkins_completed: int
    checkin_rate_pct: Optional[float]
    last_checkin_date: Optional[date]
    status_label: str


class SponsorRoleResponse(BaseModel):
    """Strict response for Role = Sponsor. ZERO private notes or escalation fields."""

    model_config = ConfigDict(extra="forbid")

    role: Role = Role.SPONSOR
    as_of_date: date
    privacy_shield_active: bool = True
    privacy_shield_message: str = (
        "Privacy Mode Active — Private coach notes and wellbeing alerts are stripped at the API layer."
    )
    stripped_field_categories: list[str] = Field(
        default_factory=lambda: ["private_note", "escalation_flag", "escalation_alert"]
    )
    coachee: CoacheeSummaryBase
    goals: list[PublicGoalView]
    sponsor_checkin: SponsorCheckinSummary
    gas_trace: ProvenanceTrace
    commitment_trace: ProvenanceTrace


class AutomatedFlagItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flag_type: FlagType
    label: str
    active: bool
    severity: str
    detail: str
    affected_goal_ids: list[str] = Field(default_factory=list)
    trace: ProvenanceTrace


class PreSessionBriefFacts(BaseModel):
    """Deterministic 60-second pre-session coach brief built strictly from Python math."""

    model_config = ConfigDict(extra="forbid")

    coachee_id: str
    display_name: str
    as_of_date: date
    days_since_last_session: Optional[int]
    last_session_date: Optional[date]
    commitment_ratio_display: str
    commitment_rate_pct: Optional[float]
    stalled_goals: list[str]
    active_flag_labels: list[str]
    recent_sponsor_checkin: str
    last_sponsor_checkin_date: Optional[date]
    current_gas_display: str
    ai_prep_allowed: bool
    ai_prep_block_reason: Optional[str] = None


class CoachCoacheeDetail(BaseModel):
    """Full coachee detail strictly for Coach role."""

    model_config = ConfigDict(extra="forbid")

    coachee: CoacheeSummaryBase
    escalation_flag: bool
    escalation_alert: Optional[str] = None
    escalation_session_ids: list[str] = Field(default_factory=list)
    goals: list[CoachGoalView]
    flags: list[AutomatedFlagItem]
    brief_facts: PreSessionBriefFacts
    gas_trace: ProvenanceTrace
    commitment_trace: ProvenanceTrace


class CoachCaseloadItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    coach_id: str
    coach_name: str
    languages: list[str]
    active_coachees: int
    max_active_coachees: int
    over_capacity: bool
    over_by: int
    utilization_display: str
    utilization_pct: float
    trace: ProvenanceTrace


class CoachRoleResponse(BaseModel):
    """Strict response for Role = Coach. Authorized to see notes & escalation banner."""

    model_config = ConfigDict(extra="forbid")

    role: Role = Role.COACH
    as_of_date: date
    coaches: list[CoachCaseloadItem]
    selected_coach_id: str
    caseload: list[CoachCoacheeDetail]
    unassigned_coachees: list[CoachCoacheeDetail]
    portfolio_flag_counts: dict[str, int]


class CohortSplitRow(BaseModel):
    model_config = ConfigDict(extra="forbid")

    group_name: str
    n: int
    mean_gas: Optional[float]
    mean_gas_display: str
    at_or_above_zero_count: int
    at_or_above_zero_pct: Optional[float]
    at_or_above_zero_display: str
    trace: ProvenanceTrace


class PartnerFlagAggregate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    flag_type: str
    label: str
    count: int
    description: str
    trace: ProvenanceTrace


class PartnerRoleResponse(BaseModel):
    """Strict response for Role = Partner. Portfolio-wide outcomes, NO notes/escalations."""

    model_config = ConfigDict(extra="forbid")

    role: Role = Role.PARTNER
    as_of_date: date
    total_valid_coachees: int
    eligible_coachees: int
    total_valid_goals: int
    total_valid_sessions: int
    mean_gas: Optional[float]
    mean_gas_display: str
    at_or_above_zero_count: int
    at_or_above_zero_pct: Optional[float]
    at_or_above_zero_display: str
    overall_commitment_rate_display: str
    overall_commitment_rate_pct: Optional[float]
    gas_formula_card: dict[str, str]
    gas_trace: ProvenanceTrace
    share_zero_plus_trace: ProvenanceTrace
    commitment_trace: ProvenanceTrace
    scope_trace: ProvenanceTrace
    role_type_splits: list[CohortSplitRow]
    nationalisation_splits: list[CohortSplitRow]
    location_splits: list[CohortSplitRow]
    coach_capacity: list[CoachCaseloadItem]
    non_sensitive_flag_counts: list[PartnerFlagAggregate]
    coachee_outcomes: list[CoacheeSummaryBase]


class DataQualityResponse(BaseModel):
    as_of_date: date
    raw_counts: dict[str, int]
    summary: DataIssuesSummary
    issues: list[DataIssue]
