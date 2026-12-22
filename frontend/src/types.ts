export type Role = "coachee" | "coach" | "sponsor" | "partner";
export type ViewTab = "workspace" | "data-quality";

export interface AppMetaResponse {
  as_of_date: string;
  inactivity_days: number;
  stagnation_sessions: number;
  commitment_threshold: number;
  gas_min: number;
  gas_max: number;
  ai_enabled: boolean;
  ai_key_configured: boolean;
  openrouter_model: string;
  openrouter_base_url: string;
  ai_max_iterations: number;
  gas_formula_summary: string;
  baseline_handling_rule: string;
  active_status_rule: string;
  escalation_alert_text_note: string;
}

export interface DataIssue {
  issue_id: string;
  file_name: string;
  csv_row: number;
  record_id: string;
  field: string;
  raw_value: string;
  normalized_value: string | null;
  severity: "High" | "Medium" | "Low";
  reason: string;
  disposition: "Blocked" | "Flagged" | "Corrected with note";
  metric_impact: string;
  related_coachee_id: string | null;
  related_goal_id: string | null;
}

export interface DataIssuesSummary {
  total_raw_rows: number;
  valid_rows: number;
  blocked_rows: number;
  flagged_rows: number;
  corrected_rows: number;
  total_issues: number;
  by_file: Record<string, { raw: number; valid: number; blocked: number; issues: number }>;
  by_disposition: Record<string, number>;
  by_severity: Record<string, number>;
}

export interface DataQualityResponse {
  as_of_date: string;
  raw_counts: Record<string, number>;
  summary: DataIssuesSummary;
  issues: DataIssue[];
}

export interface ProvenanceTrace {
  metric_key: string;
  label: string;
  display_value: string;
  formula: string;
  numerator: string;
  denominator: string;
  source_files: string[];
  included_record_ids: string[];
  excluded_issues: DataIssue[];
  handling_rule: string;
  as_of_date: string;
}

export interface GasLevelDescriptor {
  score: number;
  label: string;
  description: string;
}

export interface GoalTrendPoint {
  session_id: string;
  session_date: string;
  gas_rating: number;
  commitments_made: number;
  commitments_kept: number;
  sponsor_checkin: boolean;
  normalized: boolean;
}

export interface PublicGoalView {
  goal_id: string;
  coachee_id: string;
  goal_statement: string;
  competency: string;
  levels: GasLevelDescriptor[];
  baseline_rating: number | null;
  latest_rating: number | null;
  latest_session_date: string | null;
  delta_from_baseline: number | null;
  valid_session_count: number;
  has_post_baseline_sessions: boolean;
  stagnation_detected: boolean;
  trend: GoalTrendPoint[];
  trace: ProvenanceTrace;
}

export interface CoachSessionDetail {
  session_id: string;
  goal_id: string;
  session_date: string;
  gas_rating: number;
  commitments_made: number;
  commitments_kept: number;
  sponsor_checkin: boolean;
  private_note: string;
  escalation_flag: boolean;
  notes_on_normalization: string[];
}

export interface CoachGoalView extends PublicGoalView {
  session_notes: CoachSessionDetail[];
}

export interface CommitmentSummary {
  commitments_made: number;
  commitments_kept: number;
  hit_rate_pct: number | null;
  display_rate: string;
  below_threshold: boolean;
}

export interface CoacheeSummaryBase {
  coachee_id: string;
  display_name: string;
  bank: string;
  sub_sector: string;
  location: string;
  function: string;
  role_type: string;
  nationalisation_track: string;
  coach_id: string;
  coach_name: string;
  coach_matched: boolean;
  sponsor_role: string;
  engagement_start: string;
  engagement_end: string;
  is_active: boolean;
  gas_score: number | null;
  gas_score_display: string;
  meets_zero_threshold: boolean | null;
  eligible_goal_count: number;
  total_goal_count: number;
  last_session_date: string | null;
  days_since_last_session: number | null;
  commitments: CommitmentSummary;
}

export interface CoacheeDirectoryItem {
  coachee_id: string;
  display_name: string;
  bank: string;
  location: string;
  role_type: string;
  nationalisation_track: string;
  coach_id: string;
  coach_name: string;
  coach_matched: boolean;
  gas_score_display: string;
}

export interface CoacheeRoleResponse {
  role: "coachee";
  as_of_date: string;
  coachee: CoacheeSummaryBase;
  goals: PublicGoalView[];
  gas_trace: ProvenanceTrace;
  commitment_trace: ProvenanceTrace;
}

export interface SponsorCheckinSummary {
  total_valid_sessions: number;
  checkins_completed: number;
  checkin_rate_pct: number | null;
  last_checkin_date: string | null;
  status_label: string;
}

export interface SponsorRoleResponse {
  role: "sponsor";
  as_of_date: string;
  privacy_shield_active: boolean;
  privacy_shield_message: string;
  stripped_field_categories: string[];
  coachee: CoacheeSummaryBase;
  goals: PublicGoalView[];
  sponsor_checkin: SponsorCheckinSummary;
  gas_trace: ProvenanceTrace;
  commitment_trace: ProvenanceTrace;
}

export interface AutomatedFlagItem {
  flag_type: string;
  label: string;
  active: boolean;
  severity: "Amber" | "Crimson" | "Ok";
  detail: string;
  affected_goal_ids: string[];
  trace: ProvenanceTrace;
}

export interface PreSessionBriefFacts {
  coachee_id: string;
  display_name: string;
  as_of_date: string;
  days_since_last_session: number | null;
  last_session_date: string | null;
  commitment_ratio_display: string;
  commitment_rate_pct: number | null;
  stalled_goals: string[];
  active_flag_labels: string[];
  recent_sponsor_checkin: string;
  last_sponsor_checkin_date: string | null;
  current_gas_display: string;
  ai_prep_allowed: boolean;
  ai_prep_block_reason: string | null;
}

export interface CoachCaseloadItem {
  coach_id: string;
  coach_name: string;
  languages: string[];
  active_coachees: number;
  max_active_coachees: number;
  over_capacity: boolean;
  over_by: number;
  utilization_display: string;
  utilization_pct: number;
  trace: ProvenanceTrace;
}

export interface CoachCoacheeDetail {
  coachee: CoacheeSummaryBase;
  escalation_flag: boolean;
  escalation_alert: string | null;
  escalation_session_ids: string[];
  goals: CoachGoalView[];
  flags: AutomatedFlagItem[];
  brief_facts: PreSessionBriefFacts;
  gas_trace: ProvenanceTrace;
  commitment_trace: ProvenanceTrace;
}

export interface CoachRoleResponse {
  role: "coach";
  as_of_date: string;
  coaches: CoachCaseloadItem[];
  selected_coach_id: string;
  caseload: CoachCoacheeDetail[];
  unassigned_coachees: CoachCoacheeDetail[];
  portfolio_flag_counts: Record<string, number>;
}

export interface CohortSplitRow {
  group_name: string;
  n: number;
  mean_gas: number | null;
  mean_gas_display: string;
  at_or_above_zero_count: number;
  at_or_above_zero_pct: number | null;
  at_or_above_zero_display: string;
  trace: ProvenanceTrace;
}

export interface PartnerFlagAggregate {
  flag_type: string;
  label: string;
  count: number;
  description: string;
  trace: ProvenanceTrace;
}

export interface PartnerRoleResponse {
  role: "partner";
  as_of_date: string;
  total_valid_coachees: number;
  eligible_coachees: number;
  total_valid_goals: number;
  total_valid_sessions: number;
  mean_gas: number | null;
  mean_gas_display: string;
  at_or_above_zero_count: number;
  at_or_above_zero_pct: number | null;
  at_or_above_zero_display: string;
  overall_commitment_rate_display: string;
  overall_commitment_rate_pct: number | null;
  gas_formula_card: {
    formula: string;
    baseline_rule: string;
    scale: string;
    valid_counts: string;
  };
  gas_trace: ProvenanceTrace;
  share_zero_plus_trace: ProvenanceTrace;
  commitment_trace: ProvenanceTrace;
  scope_trace: ProvenanceTrace;
  role_type_splits: CohortSplitRow[];
  nationalisation_splits: CohortSplitRow[];
  location_splits: CohortSplitRow[];
  coach_capacity: CoachCaseloadItem[];
  non_sensitive_flag_counts: PartnerFlagAggregate[];
  coachee_outcomes: CoacheeSummaryBase[];
}

export interface AiStatusResponse {
  ai_enabled: boolean;
  key_configured: boolean;
  model_name: string;
  base_url: string;
  max_iterations: number;
  status_label: string;
}

export interface GasLevelsPayload {
  level_minus2: string;
  level_minus1: string;
  level_0: string;
  level_plus1: string;
  level_plus2: string;
  rationale?: string | null;
}

export interface PrepBriefPayload {
  bullets: string[];
  opening_question?: string | null;
}

export interface IterationAttemptRecord {
  iteration: number;
  node_path: string[];
  passed_validation: boolean;
  validation_errors: string[];
}

export interface AiDraftRecord {
  draft_id: string;
  task_type: "gas_levels" | "prep_brief";
  status: "Draft" | "Approved";
  ai_generated: boolean;
  model_name: string;
  generated_at: string;
  approved_by: string | null;
  approved_at: string | null;
  coachee_id: string | null;
  goal_statement: string | null;
  competency: string | null;
  gas_levels: GasLevelsPayload | null;
  prep_brief: PrepBriefPayload | null;
  iterations_used: number;
  max_iterations: number;
  iteration_history: IterationAttemptRecord[];
  edited_by_human: boolean;
}

export interface AiWorkflowResult {
  status: "Draft" | "Approved" | "blocked" | "disabled" | "error";
  message: string;
  draft: AiDraftRecord | null;
  node_trace: string[];
  iterations_used: number;
  iteration_history: IterationAttemptRecord[];
  guardrail_reason: string | null;
}
