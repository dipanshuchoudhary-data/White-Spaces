"""Internal strongly typed domain models, enums, and provenance records."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class Role(str, Enum):
    """Supported viewer roles enforced at the FastAPI response layer."""

    COACHEE = "coachee"
    COACH = "coach"
    SPONSOR = "sponsor"
    PARTNER = "partner"


class IssueSeverity(str, Enum):
    """Severity rating for detected data quality issues."""

    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"


class IssueDisposition(str, Enum):
    """Deterministic action taken for every detected CSV defect."""

    BLOCKED = "Blocked"
    FLAGGED = "Flagged"
    CORRECTED = "Corrected with note"


class FlagType(str, Enum):
    """The 5 automated deterministic coaching flags."""

    INACTIVITY = "no_session_28_days"
    STAGNATION = "no_rating_change_3_sessions"
    LOW_COMMITMENTS = "commitments_below_50_pct"
    ESCALATION = "escalation_flag_set"
    OVER_CAPACITY = "coach_above_max_caseload"


class CoachRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    coach_id: str
    coach_name: str
    languages: list[str]
    max_active_coachees: int
    csv_row: int


class CoacheeRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    coachee_id: str
    display_name: str
    bank: str
    sub_sector: str
    location: str
    function: str
    role_type: str
    nationalisation_track: str
    coach_id: str
    coach_matched: bool
    sponsor_role: str
    engagement_start: date
    engagement_end: date
    csv_row: int


class GoalRecord(BaseModel):
    model_config = ConfigDict(frozen=True)

    goal_id: str
    coachee_id: str
    goal_statement: str
    competency: str
    level_minus2: str
    level_minus1: str
    level_0: str
    level_plus1: str
    level_plus2: str
    baseline_rating: Optional[int]
    csv_row: int


class SessionRecord(BaseModel):
    """Internal validated session record.

    NOTE: `private_note` and `escalation_flag` MUST NEVER be returned directly
    in API responses outside the Coach-specific Pydantic response model.
    """

    model_config = ConfigDict(frozen=True)

    session_id: str
    goal_id: str
    coachee_id: str
    session_date: date
    gas_rating: int
    commitments_made: int
    commitments_kept: int
    sponsor_checkin: bool
    private_note: str
    escalation_flag: bool
    csv_row: int
    notes_on_normalization: list[str] = Field(default_factory=list)


class DataIssue(BaseModel):
    """Immutable audit record documenting one detected CSV anomaly."""

    model_config = ConfigDict(frozen=True)

    issue_id: str
    file_name: str
    csv_row: int
    record_id: str
    field: str
    raw_value: str
    normalized_value: Optional[str] = None
    severity: IssueSeverity
    reason: str
    disposition: IssueDisposition
    metric_impact: str
    related_coachee_id: Optional[str] = None
    related_goal_id: Optional[str] = None


class DataIssuesSummary(BaseModel):
    total_raw_rows: int
    valid_rows: int
    blocked_rows: int
    flagged_rows: int
    corrected_rows: int
    total_issues: int
    by_file: dict[str, dict[str, int]]
    by_disposition: dict[str, int]
    by_severity: dict[str, int]


class ValidDataset(BaseModel):
    """Complete output of the pure CSV ingestion & validation layer."""

    as_of_date: date
    coaches: dict[str, CoachRecord]
    coachees: dict[str, CoacheeRecord]
    goals: dict[str, GoalRecord]
    sessions: list[SessionRecord]
    issues: list[DataIssue]
    summary: DataIssuesSummary
    raw_counts: dict[str, int]
    blocked_session_ids: set[str]
    blocked_goal_ids: set[str]
    blocked_coachee_rows: list[int]


class ProvenanceTrace(BaseModel):
    """Row-level traceability payload powering the 'Trace to CSV' inspector drawer."""

    metric_key: str
    label: str
    display_value: str
    formula: str
    numerator: str
    denominator: str
    source_files: list[str]
    included_record_ids: list[str]
    excluded_issues: list[DataIssue] = Field(default_factory=list)
    handling_rule: str
    as_of_date: date
