import { motion } from "framer-motion";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Loader2,
  Lock,
  Search,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type {
  AiDraftRecord,
  AiStatusResponse,
  AiWorkflowResult,
  CoachCoacheeDetail,
  CoachRoleResponse,
  ProvenanceTrace,
} from "../types";

interface CoachViewProps {
  data: CoachRoleResponse;
  aiStatus: AiStatusResponse | null;
  onSelectCoach: (coachId: string) => void;
  onInspect: (trace: ProvenanceTrace) => void;
  onOpenGasDrafter: (coacheeId: string) => void;
}

export function CoachView({
  data,
  aiStatus,
  onSelectCoach,
  onInspect,
  onOpenGasDrafter,
}: CoachViewProps) {
  const allRows: CoachCoacheeDetail[] = [...data.caseload, ...data.unassigned_coachees];
  const [selectedCeId, setSelectedCeId] = useState<string>(allRows[0]?.coachee.coachee_id ?? "");
  const [prepLoading, setPrepLoading] = useState(false);
  const [prepResult, setPrepResult] = useState<AiWorkflowResult | null>(null);
  const [approvedBrief, setApprovedBrief] = useState<AiDraftRecord | null>(null);
  const [approver, setApprover] = useState("Coach Amal (C01)");

  useEffect(() => {
    const exists = allRows.some((r) => r.coachee.coachee_id === selectedCeId);
    if (!exists && allRows.length > 0) {
      setSelectedCeId(allRows[0].coachee.coachee_id);
      setPrepResult(null);
      setApprovedBrief(null);
    }
    const currentCoach = data.coaches.find((c) => c.coach_id === data.selected_coach_id);
    if (currentCoach) {
      setApprover(`${currentCoach.coach_name} (${currentCoach.coach_id})`);
    }
  }, [data.selected_coach_id, data.caseload.length]);

  const activeCoach = data.coaches.find((c) => c.coach_id === data.selected_coach_id);
  const activeDetail = allRows.find((r) => r.coachee.coachee_id === selectedCeId) ?? allRows[0];

  async function handleGeneratePrepBrief(coacheeId: string) {
    setPrepLoading(true);
    setApprovedBrief(null);
    try {
      const res = await api.draftPrepBrief({ coachee_id: coacheeId });
      setPrepResult(res);
    } finally {
      setPrepLoading(false);
    }
  }

  async function handleApprovePrep() {
    if (!prepResult?.draft || !approver.trim()) return;
    const saved = await api.approveDraft(prepResult.draft.draft_id, {
      approved_by: approver.trim(),
    });
    setApprovedBrief(saved);
  }

  return (
    <motion.div
      key={`coach-${data.selected_coach_id}`}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="space-y-6"
    >
      {/* Coach Capacity Strip */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {data.coaches.map((coach) => {
          const isSelected = coach.coach_id === data.selected_coach_id;
          return (
            <button
              key={coach.coach_id}
              type="button"
              onClick={() => {
                onSelectCoach(coach.coach_id);
                setPrepResult(null);
                setApprovedBrief(null);
              }}
              className={`rounded-xl border p-4 text-start transition-colors shadow-card ${
                isSelected
                  ? "border-ink bg-surface ring-1 ring-ink/10"
                  : "border-hairline bg-surface hover:border-ink/30"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-sm font-semibold text-ink">{coach.coach_name}</span>
                <span className="num text-[11px] font-medium text-ink-muted">{coach.coach_id}</span>
              </div>
              <div className="mt-2 flex items-baseline justify-between gap-2">
                <span
                  className={`num text-lg font-semibold ${
                    coach.over_capacity ? "text-amber-accent" : "text-emerald-accent"
                  }`}
                >
                  {coach.utilization_display}
                </span>
                {coach.over_capacity && (
                  <span className="rounded-full border border-amber-200 bg-amber-soft px-2 py-0.5 text-[10px] font-semibold text-amber-accent">
                    Over Cap
                  </span>
                )}
              </div>
              <div className="mt-2 h-1.5 w-full rounded-full bg-slate-100 overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    coach.over_capacity ? "bg-amber-accent" : "bg-emerald-accent"
                  }`}
                  style={{ width: `${Math.min(100, coach.utilization_pct)}%` }}
                />
              </div>
            </button>
          );
        })}
      </section>

      {/* Main Split: Caseload List + Selected Coachee Detail */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left: Caseload Selector */}
        <aside className="lg:col-span-4 space-y-4">
          <div className="rounded-xl border border-hairline bg-surface shadow-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-hairline px-4 py-3">
              <div className="text-start">
                <h2 className="text-sm font-semibold text-ink">
                  {activeCoach?.coach_name} Caseload
                </h2>
                <p className="text-[11px] text-ink-muted num">
                  {data.caseload.length} active · cap {activeCoach?.max_active_coachees}
                </p>
              </div>
              {activeCoach && (
                <button
                  type="button"
                  onClick={() => onInspect(activeCoach.trace)}
                  className="text-[11px] text-ink-muted hover:text-ink underline underline-offset-2"
                >
                  Trace cap
                </button>
              )}
            </div>

            <div className="divide-y divide-hairline">
              {data.caseload.map((row) => {
                const activeCount = row.flags.filter((f) => f.active).length;
                const isSelected = row.coachee.coachee_id === activeDetail?.coachee.coachee_id;
                return (
                  <button
                    key={row.coachee.coachee_id}
                    type="button"
                    onClick={() => {
                      setSelectedCeId(row.coachee.coachee_id);
                      setPrepResult(null);
                      setApprovedBrief(null);
                    }}
                    className={`w-full px-4 py-3 text-start transition-colors flex items-center justify-between gap-2 ${
                      isSelected ? "bg-canvas" : "bg-surface hover:bg-canvas/50"
                    }`}
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="num text-xs font-semibold text-ink">
                          {row.coachee.coachee_id}
                        </span>
                        <span className="text-xs font-medium text-ink truncate">
                          {row.coachee.display_name}
                        </span>
                        {row.escalation_flag && (
                          <span
                            title="Escalation active"
                            className="inline-block h-2 w-2 rounded-full bg-crimson-accent shrink-0"
                          />
                        )}
                      </div>
                      <div className="mt-0.5 text-[11px] text-ink-muted truncate">
                        {row.coachee.bank} · {row.coachee.location}
                      </div>
                    </div>
                    <div className="text-end shrink-0">
                      <div className="num text-xs font-semibold text-emerald-accent">
                        {row.coachee.gas_score_display}
                      </div>
                      <div className="text-[10px] text-ink-muted">
                        {activeCount > 0 ? `${activeCount} flag${activeCount > 1 ? "s" : ""}` : "Clear"}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {data.unassigned_coachees.length > 0 && (
            <div className="rounded-xl border border-amber-200 bg-amber-soft/50 overflow-hidden">
              <div className="border-b border-amber-200 px-4 py-2.5 text-start">
                <h3 className="text-xs font-semibold text-amber-accent">
                  Unmatched Coach Records ({data.unassigned_coachees.length})
                </h3>
                <p className="text-[11px] text-amber-accent/80">
                  Orphan coach_id in CSV — flagged, not assigned to any coach cap.
                </p>
              </div>
              {data.unassigned_coachees.map((row) => (
                <button
                  key={row.coachee.coachee_id}
                  type="button"
                  onClick={() => {
                    setSelectedCeId(row.coachee.coachee_id);
                    setPrepResult(null);
                    setApprovedBrief(null);
                  }}
                  className="w-full px-4 py-2.5 text-start flex items-center justify-between hover:bg-amber-soft transition-colors"
                >
                  <span className="text-xs font-medium text-ink">
                    <span className="num font-semibold me-1.5">{row.coachee.coachee_id}</span>
                    {row.coachee.display_name} ({row.coachee.coach_id})
                  </span>
                  <span className="num text-xs font-semibold text-emerald-accent">
                    {row.coachee.gas_score_display}
                  </span>
                </button>
              ))}
            </div>
          )}
        </aside>

        {/* Right: Selected Coachee Detail */}
        {activeDetail && (
          <div className="lg:col-span-8 space-y-5">
            {/* Exact Coach-Only Wellbeing Escalation Banner */}
            {activeDetail.escalation_flag && activeDetail.escalation_alert && (
              <div className="flex items-start gap-3 rounded-xl border border-rose-300 bg-crimson-soft px-4 py-3.5 text-crimson-accent">
                <ShieldAlert className="h-5 w-5 shrink-0 mt-0.5" />
                <div className="text-start space-y-0.5">
                  <div className="text-xs font-semibold uppercase tracking-wide">
                    Coach-Only Escalation Alert · Session(s):{" "}
                    <span className="num">{activeDetail.escalation_session_ids.join(", ")}</span>
                  </div>
                  <p className="text-sm font-semibold">{activeDetail.escalation_alert}</p>
                  <p className="text-xs text-crimson-accent/85">
                    AI drafting and prep framing are hard-blocked for this record (ICF AI ethics guardrail).
                  </p>
                </div>
              </div>
            )}

            {/* 60-Second Pre-Session Brief Card */}
            <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card space-y-4">
              <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 border-b border-hairline pb-3.5">
                <div className="text-start">
                  <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                    <ClipboardList className="h-3.5 w-3.5" />
                    60-Second Pre-Session Brief (Deterministic Python Facts)
                  </div>
                  <h2 className="mt-1 text-lg font-semibold text-ink">
                    {activeDetail.coachee.coachee_id} · {activeDetail.coachee.display_name}
                  </h2>
                </div>
                <button
                  type="button"
                  onClick={() => onOpenGasDrafter(activeDetail.coachee.coachee_id)}
                  className="inline-flex items-center gap-1.5 self-start rounded-md border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-ink/30 transition-colors"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Draft GAS Goal
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-start">
                <button
                  type="button"
                  onClick={() => onInspect(activeDetail.gas_trace)}
                  className="rounded-lg border border-hairline bg-canvas p-3 hover:border-ink/30 transition-colors text-start"
                >
                  <div className="text-[10px] font-semibold uppercase text-ink-muted">Current GAS</div>
                  <div className="mt-1 text-lg font-semibold num text-emerald-accent">
                    {activeDetail.brief_facts.current_gas_display}
                  </div>
                </button>
                <div className="rounded-lg border border-hairline bg-canvas p-3">
                  <div className="text-[10px] font-semibold uppercase text-ink-muted">Days Since Last</div>
                  <div className="mt-1 text-lg font-semibold num text-ink">
                    {activeDetail.brief_facts.days_since_last_session ?? "N/A"}d
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => onInspect(activeDetail.commitment_trace)}
                  className="rounded-lg border border-hairline bg-canvas p-3 hover:border-ink/30 transition-colors text-start"
                >
                  <div className="text-[10px] font-semibold uppercase text-ink-muted">Commitments</div>
                  <div className="mt-1 text-sm font-semibold num text-ink">
                    {activeDetail.brief_facts.commitment_ratio_display}
                  </div>
                </button>
                <div className="rounded-lg border border-hairline bg-canvas p-3">
                  <div className="text-[10px] font-semibold uppercase text-ink-muted">Sponsor Check-in</div>
                  <div className="mt-1 text-xs font-medium text-ink leading-snug">
                    {activeDetail.brief_facts.recent_sponsor_checkin}
                  </div>
                </div>
              </div>

              {activeDetail.brief_facts.stalled_goals.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-soft px-3.5 py-2.5 text-xs text-amber-accent text-start">
                  <strong>Stalled goals:</strong>{" "}
                  {activeDetail.brief_facts.stalled_goals.join(" · ")}
                </div>
              )}

              {/* Optional AI 3-bullet Prep Framing */}
              <div className="rounded-lg border border-hairline bg-canvas/60 p-3.5 space-y-2.5 text-start">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-ink">
                    Optional AI Prep Framing (3 bullets, Draft until approved)
                  </span>
                  <button
                    type="button"
                    onClick={() => handleGeneratePrepBrief(activeDetail.coachee.coachee_id)}
                    disabled={prepLoading || !activeDetail.brief_facts.ai_prep_allowed || !aiStatus?.ai_enabled || !aiStatus?.key_configured}
                    className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-xs font-medium text-white hover:bg-ink/90 disabled:opacity-45 transition-colors"
                  >
                    {prepLoading ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : !activeDetail.brief_facts.ai_prep_allowed ? (
                      <Lock className="h-3.5 w-3.5" />
                    ) : (
                      <Sparkles className="h-3.5 w-3.5" />
                    )}
                    Generate 3-Bullet Draft
                  </button>
                </div>

                {!activeDetail.brief_facts.ai_prep_allowed && (
                  <p className="text-[11px] text-crimson-accent">
                    {activeDetail.brief_facts.ai_prep_block_reason}
                  </p>
                )}

                {activeDetail.brief_facts.ai_prep_allowed &&
                  (!aiStatus?.ai_enabled || !aiStatus?.key_configured) && (
                    <p className="text-[11px] text-ink-muted">
                      {!aiStatus?.ai_enabled
                        ? "AI is OFF (kill switch active). Deterministic facts above remain 100% live."
                        : "OPENROUTER_API_KEY not configured. Add key in .env to enable AI prep bullets."}
                    </p>
                  )}

                {prepResult?.draft?.prep_brief && (
                  <div className="space-y-2.5 rounded-md border border-hairline bg-surface p-3">
                    <div className="flex items-center justify-between gap-2">
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                          approvedBrief
                            ? "border-emerald-200 bg-emerald-soft text-emerald-accent"
                            : "border-amber-200 bg-amber-soft text-amber-accent"
                        }`}
                      >
                        {approvedBrief ? `Approved by ${approvedBrief.approved_by}` : "Draft"}
                      </span>
                      <span className="num text-[10px] text-ink-muted">
                        Passes: {prepResult.iterations_used}
                      </span>
                    </div>
                    <ul className="list-disc ps-5 space-y-1 text-xs text-ink-secondary">
                      {prepResult.draft.prep_brief.bullets.map((b, i) => (
                        <li key={i}>{b}</li>
                      ))}
                    </ul>
                    {prepResult.draft.prep_brief.opening_question && (
                      <p className="text-xs italic text-ink-muted">
                        Opening question: &ldquo;{prepResult.draft.prep_brief.opening_question}&rdquo;
                      </p>
                    )}
                    {!approvedBrief && (
                      <div className="flex items-center gap-2 pt-1">
                        <input
                          value={approver}
                          onChange={(e) => setApprover(e.target.value)}
                          className="flex-1 rounded border border-hairline bg-canvas px-2.5 py-1 text-xs"
                        />
                        <button
                          type="button"
                          onClick={handleApprovePrep}
                          className="inline-flex items-center gap-1 rounded bg-emerald-accent px-3 py-1 text-xs font-semibold text-white"
                        >
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Approve
                        </button>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </section>

            {/* All 5 Automated Flags Table */}
            <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card">
              <h3 className="text-sm font-semibold text-ink text-start mb-3">
                5 Automated Flags (Relative to <span className="num">{data.as_of_date}</span>)
              </h3>
              <div className="divide-y divide-hairline">
                {activeDetail.flags.map((flag) => (
                  <div
                    key={flag.flag_type}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 py-2.5 text-start"
                  >
                    <div className="space-y-0.5 min-w-0">
                      <div className="flex items-center gap-2">
                        {flag.active ? (
                          <AlertTriangle
                            className={`h-3.5 w-3.5 shrink-0 ${
                              flag.severity === "Crimson"
                                ? "text-crimson-accent"
                                : "text-amber-accent"
                            }`}
                          />
                        ) : (
                          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-accent" />
                        )}
                        <span className="text-xs font-semibold text-ink">{flag.label}</span>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                            !flag.active
                              ? "border-emerald-200 bg-emerald-soft text-emerald-accent"
                              : flag.severity === "Crimson"
                              ? "border-rose-200 bg-crimson-soft text-crimson-accent"
                              : "border-amber-200 bg-amber-soft text-amber-accent"
                          }`}
                        >
                          {flag.active ? "Flagged" : "Clear"}
                        </span>
                      </div>
                      <p className="text-xs text-ink-secondary ps-5">{flag.detail}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => onInspect(flag.trace)}
                      className="inline-flex items-center gap-1 self-start sm:self-center shrink-0 rounded border border-hairline bg-canvas px-2 py-1 text-[11px] text-ink-secondary hover:text-ink"
                    >
                      <Search className="h-3 w-3" />
                      Trace
                    </button>
                  </div>
                ))}
              </div>
            </section>

            {/* Private Coach Notes (Coach-only RBAC section) */}
            <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card">
              <div className="flex items-center justify-between gap-2 mb-3">
                <h3 className="text-sm font-semibold text-ink text-start">
                  Private Coach Session Notes (Coach Role Only)
                </h3>
                <span className="rounded border border-hairline bg-canvas px-2 py-0.5 text-[10px] font-medium text-ink-muted">
                  Stripped from Coachee, Sponsor &amp; Partner APIs
                </span>
              </div>
              <div className="space-y-3">
                {activeDetail.goals.map((g) => (
                  <div key={g.goal_id} className="rounded-lg border border-hairline bg-canvas/50 p-3 text-start">
                    <div className="text-xs font-semibold text-ink mb-2">
                      <span className="num me-1.5">{g.goal_id}</span> {g.competency}
                    </div>
                    <div className="divide-y divide-hairline">
                      {g.session_notes.map((sn) => (
                        <div key={sn.session_id} className="py-1.5 flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex flex-wrap items-center gap-2 min-w-0">
                            <span className="num text-ink-muted">{sn.session_id}</span>
                            <span className="num text-ink-muted">{sn.session_date}</span>
                            <span className="text-ink-secondary">{sn.private_note}</span>
                            {sn.escalation_flag && (
                              <span className="rounded border border-rose-200 bg-crimson-soft px-1.5 py-0.5 text-[10px] font-semibold text-crimson-accent">
                                Escalation Y
                              </span>
                            )}
                            {sn.notes_on_normalization.length > 0 && (
                              <span className="rounded border border-amber-200 bg-amber-soft px-1.5 py-0.5 text-[10px] text-amber-accent">
                                Normalized
                              </span>
                            )}
                          </div>
                          <span className="num font-semibold text-emerald-accent">
                            {sn.gas_rating > 0 ? `+${sn.gas_rating}` : sn.gas_rating}
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}
      </div>
    </motion.div>
  );
}
