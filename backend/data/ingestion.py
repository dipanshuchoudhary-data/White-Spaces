"""Pure CSV ingestion, validation, deduplication, and audit logging.

Reads the 4 untouched raw sample CSVs directly using their exact headers,
never mutating the source files. Emits:
1. Validated domain records (`coaches`, `coachees`, `goals`, `sessions`).
2. Immutable `DataIssue` log recording every anomaly, 1-based CSV row line,
   raw value, normalized value (when corrected), severity, disposition
   (`Blocked`, `Flagged`, or `Corrected with note`), and metric impact.
"""

from __future__ import annotations

import csv
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Optional

from backend.config import settings
from backend.models.domain import (
    CoachRecord,
    CoacheeRecord,
    DataIssue,
    DataIssuesSummary,
    GoalRecord,
    IssueDisposition,
    IssueSeverity,
    SessionRecord,
    ValidDataset,
)

# Canonical tokens (used to detect/normalize spelling & casing drift)
_BOOL_TRUE = {"y", "yes", "true", "1"}
_BOOL_FALSE = {"n", "no", "false", "0"}
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DMY_SLASH_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")


def _read_csv_rows(path: Path) -> list[tuple[int, dict[str, str]]]:
    """Read CSV preserving exact 1-based line numbers (header = line 1, data starts at 2)."""
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return [(idx, {k: (v if v is not None else "") for k, v in row.items()}) for idx, row in enumerate(reader, start=2)]


def _parse_date_with_audit(raw: str) -> tuple[Optional[date], bool, str]:
    """Parse ISO YYYY-MM-DD (or unambiguous DD/MM/YYYY with normalization note).

    Returns: (parsed_date, was_corrected, note_or_error)
    """
    cleaned = raw.strip()
    if not cleaned:
        return None, False, "Blank date value"

    if _ISO_DATE_RE.match(cleaned):
        try:
            return date.fromisoformat(cleaned), False, ""
        except ValueError:
            return None, False, f"Impossible ISO calendar date: '{raw}'"

    m = _DMY_SLASH_RE.match(cleaned)
    if m:
        day_val, month_val, year_val = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            parsed = date(year_val, month_val, day_val)
            # Only silently auto-correct when unambiguous (day > 12) or standard DD/MM/YYYY
            return (
                parsed,
                True,
                f"Non-ISO date format '{raw}' normalized from DD/MM/YYYY to '{parsed.isoformat()}'",
            )
        except ValueError:
            return None, False, f"Impossible DD/MM/YYYY date: '{raw}'"

    return None, False, f"Unrecognized date format: '{raw}' (expected YYYY-MM-DD)"


def _parse_bool_with_audit(raw: str) -> tuple[Optional[bool], bool, str]:
    """Parse canonical Y/N flag; normalize 'yes'/'no'/'true'/'false'/'1'/'0' with note."""
    cleaned = raw.strip()
    if cleaned == "Y":
        return True, False, ""
    if cleaned == "N":
        return False, False, ""
    low = cleaned.lower()
    if low in _BOOL_TRUE:
        return True, True, f"Non-canonical boolean '{raw}' normalized to 'Y'"
    if low in _BOOL_FALSE:
        return False, True, f"Non-canonical boolean '{raw}' normalized to 'N'"
    return None, False, f"Invalid boolean token '{raw}' (expected Y or N)"


def _parse_int(raw: str) -> tuple[Optional[int], str]:
    cleaned = raw.strip()
    if cleaned == "":
        return None, "blank"
    try:
        # Reject floats like "1.5"
        if "." in cleaned:
            return None, f"non-integer '{raw}'"
        return int(cleaned), ""
    except ValueError:
        return None, f"non-numeric '{raw}'"


def _canonicalize_whitespace(
    value: str,
    file_name: str,
    csv_row: int,
    record_id: str,
    field: str,
    issues: list[DataIssue],
    issue_counter: list[int],
    coachee_id: Optional[str] = None,
    goal_id: Optional[str] = None,
) -> str:
    stripped = value.strip()
    if stripped != value:
        issue_counter[0] += 1
        issues.append(
            DataIssue(
                issue_id=f"DQ-{issue_counter[0]:03d}",
                file_name=file_name,
                csv_row=csv_row,
                record_id=record_id,
                field=field,
                raw_value=repr(value),
                normalized_value=stripped,
                severity=IssueSeverity.LOW,
                reason="Leading or trailing whitespace trimmed.",
                disposition=IssueDisposition.CORRECTED,
                metric_impact="None; string normalized cleanly for matching and display.",
                related_coachee_id=coachee_id,
                related_goal_id=goal_id,
            )
        )
    return stripped


def load_and_validate_dataset(
    data_dir: Optional[Path] = None,
    as_of_date: Optional[date] = None,
) -> ValidDataset:
    """Ingest and validate all 4 raw CSV files deterministically."""
    base_dir = Path(data_dir) if data_dir is not None else settings.data_dir
    ref_date = as_of_date if as_of_date is not None else settings.as_of_date

    issues: list[DataIssue] = []
    issue_counter = [0]

    def add_issue(
        *,
        file_name: str,
        csv_row: int,
        record_id: str,
        field: str,
        raw_value: str,
        severity: IssueSeverity,
        reason: str,
        disposition: IssueDisposition,
        metric_impact: str,
        normalized_value: Optional[str] = None,
        related_coachee_id: Optional[str] = None,
        related_goal_id: Optional[str] = None,
    ) -> None:
        issue_counter[0] += 1
        issues.append(
            DataIssue(
                issue_id=f"DQ-{issue_counter[0]:03d}",
                file_name=file_name,
                csv_row=csv_row,
                record_id=record_id,
                field=field,
                raw_value=raw_value,
                normalized_value=normalized_value,
                severity=severity,
                reason=reason,
                disposition=disposition,
                metric_impact=metric_impact,
                related_coachee_id=related_coachee_id,
                related_goal_id=related_goal_id,
            )
        )

    # 1. Coaches
    raw_coaches = _read_csv_rows(base_dir / "coaches.csv")
    coaches: dict[str, CoachRecord] = {}
    blocked_coach_rows = 0
    for row_num, row in raw_coaches:
        cid = _canonicalize_whitespace(row.get("coach_id", ""), "coaches.csv", row_num, row.get("coach_id", f"row-{row_num}"), "coach_id", issues, issue_counter)
        cname = _canonicalize_whitespace(row.get("coach_name", ""), "coaches.csv", row_num, cid or f"row-{row_num}", "coach_name", issues, issue_counter)
        if not cid or not cname:
            blocked_coach_rows += 1
            add_issue(
                file_name="coaches.csv",
                csv_row=row_num,
                record_id=cid or f"row-{row_num}",
                field="coach_id/coach_name",
                raw_value=f"{cid}|{cname}",
                severity=IssueSeverity.HIGH,
                reason="Missing required coach identifier or name.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Coach row excluded from caseload capacity checks.",
            )
            continue
        if cid in coaches:
            blocked_coach_rows += 1
            add_issue(
                file_name="coaches.csv",
                csv_row=row_num,
                record_id=cid,
                field="coach_id",
                raw_value=cid,
                severity=IssueSeverity.HIGH,
                reason=f"Duplicate coach_id '{cid}' (first seen on line {coaches[cid].csv_row}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Duplicate coach row excluded; first occurrence retained.",
            )
            continue
        max_cap, cap_err = _parse_int(row.get("max_active_coachees", ""))
        if max_cap is None or max_cap < 1:
            blocked_coach_rows += 1
            add_issue(
                file_name="coaches.csv",
                csv_row=row_num,
                record_id=cid,
                field="max_active_coachees",
                raw_value=row.get("max_active_coachees", ""),
                severity=IssueSeverity.HIGH,
                reason=f"Invalid max_active_coachees ({cap_err or 'must be >= 1'}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Coach row excluded from capacity flag calculation.",
            )
            continue
        langs = [p.strip() for p in row.get("languages", "").split(";") if p.strip()]
        coaches[cid] = CoachRecord(
            coach_id=cid,
            coach_name=cname,
            languages=langs,
            max_active_coachees=max_cap,
            csv_row=row_num,
        )

    # 2. Coachees
    raw_coachees = _read_csv_rows(base_dir / "coachees.csv")
    coachees: dict[str, CoacheeRecord] = {}
    blocked_coachee_rows: list[int] = []
    for row_num, row in raw_coachees:
        ce_id = _canonicalize_whitespace(row.get("coachee_id", ""), "coachees.csv", row_num, row.get("coachee_id", f"row-{row_num}"), "coachee_id", issues, issue_counter)
        if not ce_id:
            blocked_coachee_rows.append(row_num)
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=f"row-{row_num}",
                field="coachee_id",
                raw_value="",
                severity=IssueSeverity.HIGH,
                reason="Missing required coachee_id.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Coachee row excluded from all metrics.",
            )
            continue
        if ce_id in coachees:
            blocked_coachee_rows.append(row_num)
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="coachee_id",
                raw_value=ce_id,
                severity=IssueSeverity.HIGH,
                reason=f"Duplicate coachee record for '{ce_id}' (first seen on line {coachees[ce_id].csv_row}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact=(
                    f"Deduplicated (line {coachees[ce_id].csv_row} retained). Prevents double-counting "
                    f"coachee in cohort denominator and coach {coachees[ce_id].coach_id} caseload."
                ),
                related_coachee_id=ce_id,
            )
            continue

        start_d, start_corr, start_note = _parse_date_with_audit(row.get("engagement_start", ""))
        end_d, end_corr, end_note = _parse_date_with_audit(row.get("engagement_end", ""))
        if start_d is None or end_d is None:
            blocked_coachee_rows.append(row_num)
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="engagement_start/engagement_end",
                raw_value=f"{row.get('engagement_start', '')} .. {row.get('engagement_end', '')}",
                severity=IssueSeverity.HIGH,
                reason=f"Invalid engagement date(s): {start_note} {end_note}".strip(),
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Coachee row excluded from cohort and active-caseload calculations.",
                related_coachee_id=ce_id,
            )
            continue
        if start_d > end_d:
            blocked_coachee_rows.append(row_num)
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="engagement_start/engagement_end",
                raw_value=f"{start_d.isoformat()} > {end_d.isoformat()}",
                severity=IssueSeverity.HIGH,
                reason="engagement_start is after engagement_end.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Coachee row excluded due to impossible engagement window.",
                related_coachee_id=ce_id,
            )
            continue
        if start_corr:
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="engagement_start",
                raw_value=row.get("engagement_start", ""),
                normalized_value=start_d.isoformat(),
                severity=IssueSeverity.LOW,
                reason=start_note,
                disposition=IssueDisposition.CORRECTED,
                metric_impact="Date normalized cleanly; coachee retained.",
                related_coachee_id=ce_id,
            )
        if end_corr:
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="engagement_end",
                raw_value=row.get("engagement_end", ""),
                normalized_value=end_d.isoformat(),
                severity=IssueSeverity.LOW,
                reason=end_note,
                disposition=IssueDisposition.CORRECTED,
                metric_impact="Date normalized cleanly; coachee retained.",
                related_coachee_id=ce_id,
            )

        coach_id = _canonicalize_whitespace(row.get("coach_id", ""), "coachees.csv", row_num, ce_id, "coach_id", issues, issue_counter, coachee_id=ce_id)
        coach_matched = coach_id in coaches
        if not coach_matched:
            valid_list = ", ".join(sorted(coaches.keys()))
            add_issue(
                file_name="coachees.csv",
                csv_row=row_num,
                record_id=ce_id,
                field="coach_id",
                raw_value=coach_id,
                severity=IssueSeverity.HIGH,
                reason=(
                    f"Orphan coach reference: '{coach_id}' does not exist in coaches.csv "
                    f"(valid coaches: {valid_list})."
                ),
                disposition=IssueDisposition.FLAGGED,
                metric_impact=(
                    "Coachee retained in portfolio GAS metrics with unmatched-coach warning; "
                    "not added to any valid coach caseload and no coach row fabricated."
                ),
                related_coachee_id=ce_id,
            )

        coachees[ce_id] = CoacheeRecord(
            coachee_id=ce_id,
            display_name=_canonicalize_whitespace(row.get("display_name", ""), "coachees.csv", row_num, ce_id, "display_name", issues, issue_counter, coachee_id=ce_id),
            bank=_canonicalize_whitespace(row.get("bank", ""), "coachees.csv", row_num, ce_id, "bank", issues, issue_counter, coachee_id=ce_id),
            sub_sector=_canonicalize_whitespace(row.get("sub_sector", ""), "coachees.csv", row_num, ce_id, "sub_sector", issues, issue_counter, coachee_id=ce_id),
            location=_canonicalize_whitespace(row.get("location", ""), "coachees.csv", row_num, ce_id, "location", issues, issue_counter, coachee_id=ce_id),
            function=_canonicalize_whitespace(row.get("function", ""), "coachees.csv", row_num, ce_id, "function", issues, issue_counter, coachee_id=ce_id),
            role_type=_canonicalize_whitespace(row.get("role_type", ""), "coachees.csv", row_num, ce_id, "role_type", issues, issue_counter, coachee_id=ce_id),
            nationalisation_track=_canonicalize_whitespace(row.get("nationalisation_track", ""), "coachees.csv", row_num, ce_id, "nationalisation_track", issues, issue_counter, coachee_id=ce_id),
            coach_id=coach_id,
            coach_matched=coach_matched,
            sponsor_role=_canonicalize_whitespace(row.get("sponsor_role", ""), "coachees.csv", row_num, ce_id, "sponsor_role", issues, issue_counter, coachee_id=ce_id),
            engagement_start=start_d,
            engagement_end=end_d,
            csv_row=row_num,
        )

    # 3. Goals
    raw_goals = _read_csv_rows(base_dir / "goals.csv")
    goals: dict[str, GoalRecord] = {}
    blocked_goal_ids: set[str] = set()
    blocked_goal_rows = 0
    for row_num, row in raw_goals:
        gid = _canonicalize_whitespace(row.get("goal_id", ""), "goals.csv", row_num, row.get("goal_id", f"row-{row_num}"), "goal_id", issues, issue_counter)
        ce_id = _canonicalize_whitespace(row.get("coachee_id", ""), "goals.csv", row_num, gid or f"row-{row_num}", "coachee_id", issues, issue_counter)
        if not gid:
            blocked_goal_rows += 1
            add_issue(
                file_name="goals.csv",
                csv_row=row_num,
                record_id=f"row-{row_num}",
                field="goal_id",
                raw_value="",
                severity=IssueSeverity.HIGH,
                reason="Missing required goal_id.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Goal row excluded from all calculations.",
            )
            continue
        if gid in goals:
            blocked_goal_rows += 1
            add_issue(
                file_name="goals.csv",
                csv_row=row_num,
                record_id=gid,
                field="goal_id",
                raw_value=gid,
                severity=IssueSeverity.HIGH,
                reason=f"Duplicate goal_id '{gid}' (first seen on line {goals[gid].csv_row}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Duplicate goal excluded; first occurrence retained.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        levels = {
            k: row.get(k, "").strip()
            for k in ("level_minus2", "level_minus1", "level_0", "level_plus1", "level_plus2")
        }
        short_levels = [k for k, v in levels.items() if len(v) < settings.min_level_description_length]

        if ce_id not in coachees:
            blocked_goal_rows += 1
            blocked_goal_ids.add(gid)
            add_issue(
                file_name="goals.csv",
                csv_row=row_num,
                record_id=gid,
                field="coachee_id",
                raw_value=ce_id,
                severity=IssueSeverity.HIGH,
                reason=f"Orphan coachee reference: '{ce_id}' does not exist in coachees.csv.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Excluded from all goal counts, GAS means, and cohort metrics.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            if short_levels:
                summary_levels = " / ".join(levels[k] or "<blank>" for k in ("level_minus2", "level_minus1", "level_0", "level_plus1", "level_plus2"))
                add_issue(
                    file_name="goals.csv",
                    csv_row=row_num,
                    record_id=gid,
                    field=",".join(short_levels),
                    raw_value=summary_levels,
                    severity=IssueSeverity.LOW,
                    reason=(
                        f"Terse/placeholder GAS level descriptors (<{settings.min_level_description_length} chars); "
                        "not behaviorally anchored."
                    ),
                    disposition=IssueDisposition.FLAGGED,
                    metric_impact="Secondary quality note on already-blocked orphan goal G050.",
                    related_coachee_id=ce_id,
                    related_goal_id=gid,
                )
            continue

        if short_levels:
            add_issue(
                file_name="goals.csv",
                csv_row=row_num,
                record_id=gid,
                field=",".join(short_levels),
                raw_value=" / ".join(levels[k] or "<blank>" for k in short_levels),
                severity=IssueSeverity.LOW,
                reason=f"GAS level descriptor(s) shorter than {settings.min_level_description_length} characters.",
                disposition=IssueDisposition.FLAGGED,
                metric_impact="Goal retained; coach should rewrite terse level descriptions before sign-off.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )

        raw_baseline = row.get("baseline_rating", "")
        baseline_val: Optional[int] = None
        if raw_baseline.strip() == "":
            add_issue(
                file_name="goals.csv",
                csv_row=row_num,
                record_id=gid,
                field="baseline_rating",
                raw_value="",
                severity=IssueSeverity.MEDIUM,
                reason="Missing baseline rating (blank cell).",
                disposition=IssueDisposition.FLAGGED,
                metric_impact=(
                    "Goal retained using valid session ratings for latest GAS; "
                    "delta from baseline is reported as N/A (never imputed)."
                ),
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
        else:
            parsed_b, b_err = _parse_int(raw_baseline)
            if parsed_b is None or parsed_b < settings.gas_min or parsed_b > settings.gas_max:
                add_issue(
                    file_name="goals.csv",
                    csv_row=row_num,
                    record_id=gid,
                    field="baseline_rating",
                    raw_value=raw_baseline,
                    severity=IssueSeverity.MEDIUM,
                    reason=(
                        f"Invalid baseline_rating '{raw_baseline}' "
                        f"({b_err or f'outside [{settings.gas_min}, {settings.gas_max}]'})."
                    ),
                    disposition=IssueDisposition.FLAGGED,
                    metric_impact="Invalid baseline ignored; delta from baseline reported as N/A.",
                    related_coachee_id=ce_id,
                    related_goal_id=gid,
                )
            else:
                baseline_val = parsed_b

        goals[gid] = GoalRecord(
            goal_id=gid,
            coachee_id=ce_id,
            goal_statement=row.get("goal_statement", "").strip(),
            competency=row.get("competency", "").strip(),
            level_minus2=levels["level_minus2"],
            level_minus1=levels["level_minus1"],
            level_0=levels["level_0"],
            level_plus1=levels["level_plus1"],
            level_plus2=levels["level_plus2"],
            baseline_rating=baseline_val,
            csv_row=row_num,
        )

    # 4. Sessions
    raw_sessions = _read_csv_rows(base_dir / "sessions.csv")
    sessions: list[SessionRecord] = []
    seen_session_ids: dict[str, int] = {}
    blocked_session_ids: set[str] = set()
    blocked_session_rows = 0

    for row_num, row in raw_sessions:
        sid = _canonicalize_whitespace(row.get("session_id", ""), "sessions.csv", row_num, row.get("session_id", f"row-{row_num}"), "session_id", issues, issue_counter)
        gid = _canonicalize_whitespace(row.get("goal_id", ""), "sessions.csv", row_num, sid or f"row-{row_num}", "goal_id", issues, issue_counter)
        ce_id = _canonicalize_whitespace(row.get("coachee_id", ""), "sessions.csv", row_num, sid or f"row-{row_num}", "coachee_id", issues, issue_counter)
        norm_notes: list[str] = []

        if not sid:
            blocked_session_rows += 1
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=f"row-{row_num}",
                field="session_id",
                raw_value="",
                severity=IssueSeverity.HIGH,
                reason="Missing required session_id.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Session row excluded from all calculations.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        if sid in seen_session_ids:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="session_id",
                raw_value=sid,
                severity=IssueSeverity.HIGH,
                reason=f"Duplicate session_id '{sid}' (first seen on line {seen_session_ids[sid]}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Duplicate session excluded; first occurrence retained.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        seen_session_ids[sid] = row_num

        # Cross-file referential integrity
        if ce_id not in coachees:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="coachee_id",
                raw_value=ce_id,
                severity=IssueSeverity.HIGH,
                reason=f"Orphan coachee reference '{ce_id}' (missing from coachees.csv).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Session excluded from all metrics and flags.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        if gid not in goals:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="goal_id",
                raw_value=gid,
                severity=IssueSeverity.HIGH,
                reason=f"Orphan or blocked goal reference '{gid}'.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Session excluded from all metrics and flags.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        if goals[gid].coachee_id != ce_id:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="goal_id/coachee_id",
                raw_value=f"{gid}/{ce_id}",
                severity=IssueSeverity.HIGH,
                reason=f"Cross-file mismatch: goal '{gid}' belongs to '{goals[gid].coachee_id}', not '{ce_id}'.",
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Session excluded to prevent cross-coachee metric contamination.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        # Date validation & normalization
        raw_date = row.get("session_date", "")
        s_date, date_corrected, date_msg = _parse_date_with_audit(raw_date)
        if s_date is None:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="session_date",
                raw_value=raw_date,
                severity=IssueSeverity.HIGH,
                reason=date_msg,
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Session excluded from GAS, chronology, trend, and inactivity calculations.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        if s_date > ref_date:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="session_date",
                raw_value=raw_date,
                severity=IssueSeverity.HIGH,
                reason=(
                    f"Future session date '{s_date.isoformat()}' exceeds reference date "
                    f"'{ref_date.isoformat()}' by {(s_date - ref_date).days} days."
                ),
                disposition=IssueDisposition.BLOCKED,
                metric_impact=(
                    f"Excluded from {gid} / {ce_id} GAS score, trends, commitments, and recency checks."
                ),
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        ce_rec = coachees[ce_id]
        if s_date < ce_rec.engagement_start or s_date > ce_rec.engagement_end:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="session_date",
                raw_value=raw_date,
                severity=IssueSeverity.HIGH,
                reason=(
                    f"Session date '{s_date.isoformat()}' is outside {ce_id} engagement window "
                    f"[{ce_rec.engagement_start.isoformat()} .. {ce_rec.engagement_end.isoformat()}]."
                ),
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {gid} / {ce_id} GAS score, trends, commitments, and flags.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        # GAS rating validation
        raw_gas = row.get("gas_rating", "")
        gas_val, gas_err = _parse_int(raw_gas)
        if gas_val is None:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="gas_rating",
                raw_value=raw_gas,
                severity=IssueSeverity.HIGH,
                reason=f"Missing or non-integer GAS rating ({gas_err}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {gid} / {ce_id} GAS mean, trend chart, stagnation, and commitment totals.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        if gas_val < settings.gas_min or gas_val > settings.gas_max:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="gas_rating",
                raw_value=raw_gas,
                severity=IssueSeverity.HIGH,
                reason=(
                    f"GAS rating '{gas_val}' is outside valid scale "
                    f"[{settings.gas_min}, {settings.gas_max}]."
                ),
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {gid} / {ce_id} GAS mean, trend chart, stagnation, and commitment totals.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        # Commitments validation
        raw_made = row.get("commitments_made", "")
        raw_kept = row.get("commitments_kept", "")
        made_val, made_err = _parse_int(raw_made)
        kept_val, kept_err = _parse_int(raw_kept)
        if made_val is None or kept_val is None or made_val < 0 or kept_val < 0:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="commitments_made/commitments_kept",
                raw_value=f"{raw_kept}/{raw_made}",
                severity=IssueSeverity.HIGH,
                reason=f"Invalid commitment count(s) (made={made_err or made_val}, kept={kept_err or kept_val}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {ce_id} commitment rate and session metrics.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue
        if kept_val > made_val:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="commitments_kept/commitments_made",
                raw_value=f"{kept_val} kept / {made_val} made",
                severity=IssueSeverity.HIGH,
                reason=f"Impossible commitment ratio: commitments_kept ({kept_val}) exceeds commitments_made ({made_val}).",
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {ce_id} commitment hit rate (prevents >100% distortion) and session metrics.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        # Boolean flags validation / canonicalization
        raw_checkin = row.get("sponsor_checkin", "")
        checkin_val, checkin_corr, checkin_msg = _parse_bool_with_audit(raw_checkin)
        if checkin_val is None:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="sponsor_checkin",
                raw_value=raw_checkin,
                severity=IssueSeverity.MEDIUM,
                reason=checkin_msg,
                disposition=IssueDisposition.BLOCKED,
                metric_impact=f"Excluded from {ce_id} sponsor check-in and session metrics.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        raw_esc = row.get("escalation_flag", "")
        esc_val, esc_corr, esc_msg = _parse_bool_with_audit(raw_esc)
        if esc_val is None:
            blocked_session_rows += 1
            blocked_session_ids.add(sid)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="escalation_flag",
                raw_value=raw_esc,
                severity=IssueSeverity.HIGH,
                reason=esc_msg,
                disposition=IssueDisposition.BLOCKED,
                metric_impact="Excluded due to ambiguous escalation indicator (unsafe to assume false).",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
            continue

        # Row passed all blocking checks — now record any 'Corrected with note' normalizations
        if date_corrected:
            norm_notes.append(date_msg)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="session_date",
                raw_value=raw_date,
                normalized_value=s_date.isoformat(),
                severity=IssueSeverity.LOW,
                reason=date_msg,
                disposition=IssueDisposition.CORRECTED,
                metric_impact=f"Session retained in chronological order for {gid} / {ce_id}.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
        if checkin_corr:
            norm_notes.append(checkin_msg)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="sponsor_checkin",
                raw_value=raw_checkin,
                normalized_value="Y" if checkin_val else "N",
                severity=IssueSeverity.LOW,
                reason=checkin_msg,
                disposition=IssueDisposition.CORRECTED,
                metric_impact="Session retained with canonical sponsor check-in token.",
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )
        if esc_corr:
            norm_notes.append(esc_msg)
            add_issue(
                file_name="sessions.csv",
                csv_row=row_num,
                record_id=sid,
                field="escalation_flag",
                raw_value=raw_esc,
                normalized_value="Y" if esc_val else "N",
                severity=IssueSeverity.HIGH if esc_val else IssueSeverity.LOW,
                reason=esc_msg,
                disposition=IssueDisposition.CORRECTED,
                metric_impact=(
                    f"Session retained and escalation alert ACTIVE for {ce_id} "
                    "(protects wellbeing protocol & AI hard-block)."
                    if esc_val
                    else "Normalized cleanly; escalation inactive."
                ),
                related_coachee_id=ce_id,
                related_goal_id=gid,
            )

        sessions.append(
            SessionRecord(
                session_id=sid,
                goal_id=gid,
                coachee_id=ce_id,
                session_date=s_date,
                gas_rating=gas_val,
                commitments_made=made_val,
                commitments_kept=kept_val,
                sponsor_checkin=checkin_val,
                private_note=row.get("private_note", "").strip(),
                escalation_flag=esc_val,
                csv_row=row_num,
                notes_on_normalization=norm_notes,
            )
        )

    # Sort sessions chronologically with deterministic session_id tie-breaker
    sessions.sort(key=lambda s: (s.session_date, s.session_id))

    # Build summary statistics (distinguish distinct affected rows vs total issue entries)
    raw_counts = {
        "coaches.csv": len(raw_coaches),
        "coachees.csv": len(raw_coachees),
        "goals.csv": len(raw_goals),
        "sessions.csv": len(raw_sessions),
    }
    valid_counts = {
        "coaches.csv": len(coaches),
        "coachees.csv": len(coachees),
        "goals.csv": len(goals),
        "sessions.csv": len(sessions),
    }
    blocked_counts = {
        "coaches.csv": blocked_coach_rows,
        "coachees.csv": len(blocked_coachee_rows),
        "goals.csv": blocked_goal_rows,
        "sessions.csv": blocked_session_rows,
    }

    by_disp: dict[str, int] = {d.value: 0 for d in IssueDisposition}
    by_sev: dict[str, int] = {s.value: 0 for s in IssueSeverity}
    by_file: dict[str, dict[str, int]] = {}
    flagged_row_keys: set[tuple[str, int]] = set()
    corrected_row_keys: set[tuple[str, int]] = set()

    for issue in issues:
        by_disp[issue.disposition.value] = by_disp.get(issue.disposition.value, 0) + 1
        by_sev[issue.severity.value] = by_sev.get(issue.severity.value, 0) + 1
        if issue.disposition == IssueDisposition.FLAGGED:
            flagged_row_keys.add((issue.file_name, issue.csv_row))
        elif issue.disposition == IssueDisposition.CORRECTED:
            corrected_row_keys.add((issue.file_name, issue.csv_row))

    issues_per_file: dict[str, int] = defaultdict(int)
    for issue in issues:
        issues_per_file[issue.file_name] += 1

    for fname in ("coaches.csv", "coachees.csv", "goals.csv", "sessions.csv"):
        by_file[fname] = {
            "raw": raw_counts[fname],
            "valid": valid_counts[fname],
            "blocked": blocked_counts[fname],
            "issues": issues_per_file[fname],
        }

    total_raw = sum(raw_counts.values())
    total_valid = sum(valid_counts.values())
    total_blocked = sum(blocked_counts.values())

    summary = DataIssuesSummary(
        total_raw_rows=total_raw,
        valid_rows=total_valid,
        blocked_rows=total_blocked,
        flagged_rows=len(flagged_row_keys),
        corrected_rows=len(corrected_row_keys),
        total_issues=len(issues),
        by_file=by_file,
        by_disposition=by_disp,
        by_severity=by_sev,
    )

    return ValidDataset(
        as_of_date=ref_date,
        coaches=coaches,
        coachees=coachees,
        goals=goals,
        sessions=sessions,
        issues=issues,
        summary=summary,
        raw_counts=raw_counts,
        blocked_session_ids=blocked_session_ids,
        blocked_goal_ids=blocked_goal_ids,
        blocked_coachee_rows=blocked_coachee_rows,
    )
