import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, Loader2, ShieldAlert, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { api } from "../api/client";
import type {
  AiDraftRecord,
  AiStatusResponse,
  AiWorkflowResult,
  GasLevelsPayload,
} from "../types";

interface AiDraftDrawerProps {
  open: boolean;
  onClose: () => void;
  aiStatus: AiStatusResponse | null;
  defaultCoacheeId?: string;
  onDraftSaved?: (draft: AiDraftRecord) => void;
}

const LEVEL_FIELDS: Array<{ key: keyof GasLevelsPayload; label: string }> = [
  { key: "level_minus2", label: "-2 · Worse than today" },
  { key: "level_minus1", label: "-1 · No change" },
  { key: "level_0", label: "0 · Expected outcome" },
  { key: "level_plus1", label: "+1 · Better than expected" },
  { key: "level_plus2", label: "+2 · Best plausible" },
];

export function AiDraftDrawer({
  open,
  onClose,
  aiStatus,
  defaultCoacheeId,
  onDraftSaved,
}: AiDraftDrawerProps) {
  const [goalStatement, setGoalStatement] = useState(
    "Improve stakeholder communication so treasury risk briefings are rated clear first time"
  );
  const [competency, setCompetency] = useState("Explaining risk to non-finance peers");
  const [roleContext, setRoleContext] = useState("BFSI middle manager (UAE/KSA)");
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<AiWorkflowResult | null>(null);
  const [editableLevels, setEditableLevels] = useState<GasLevelsPayload | null>(null);
  const [approverName, setApproverName] = useState("Coach Amal (C01)");
  const [approving, setApproving] = useState(false);
  const [approvedRecord, setApprovedRecord] = useState<AiDraftRecord | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const disabled = !aiStatus?.ai_enabled || !aiStatus?.key_configured;

  async function handleGenerate() {
    setLoading(true);
    setErrorMsg(null);
    setApprovedRecord(null);
    try {
      const res = await api.draftGasLevels({
        goal_statement: goalStatement,
        competency,
        role_context: roleContext,
        coachee_id: defaultCoacheeId,
      });
      setResult(res);
      if (res.draft?.gas_levels) {
        setEditableLevels({ ...res.draft.gas_levels });
        onDraftSaved?.(res.draft);
      } else {
        setEditableLevels(null);
      }
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Failed to run AI workflow.");
    } finally {
      setLoading(false);
    }
  }

  async function handleApprove() {
    if (!result?.draft || !editableLevels || !approverName.trim()) return;
    setApproving(true);
    setErrorMsg(null);
    try {
      const saved = await api.approveDraft(result.draft.draft_id, {
        approved_by: approverName.trim(),
        gas_levels: editableLevels,
      });
      setApprovedRecord(saved);
      onDraftSaved?.(saved);
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : "Failed to approve draft.");
    } finally {
      setApproving(false);
    }
  }

  return (
    <AnimatePresence>
      {open && (
        <>
          <motion.div
            key="ai-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-ink/20 backdrop-blur-[1px]"
          />
          <motion.aside
            key="ai-panel"
            role="dialog"
            aria-label="AI GAS 5-Level Drafter"
            initial={{ opacity: 0, x: 24 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 24 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="fixed inset-y-0 end-0 z-50 flex w-full max-w-lg flex-col border-s border-hairline bg-surface shadow-drawer"
          >
            <div className="flex items-start justify-between gap-3 border-b border-hairline px-5 py-4">
              <div className="text-start">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  <Sparkles className="h-3.5 w-3.5" />
                  LangGraph GAS Drafter
                </div>
                <h2 className="mt-1 text-base font-semibold text-ink">
                  Draft 5-Level GAS Rubric
                </h2>
                <p className="mt-0.5 text-xs text-ink-secondary">
                  Iterative validation loop (up to {aiStatus?.max_iterations ?? 3} passes) ·{" "}
                  <span className="font-mono">{aiStatus?.model_name ?? "OpenRouter"}</span>
                </p>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close drafter"
                className="rounded-md p-1.5 text-ink-muted hover:bg-canvas hover:text-ink transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-4 text-start">
              {/* Calm disabled notice if kill switch OFF or key unconfigured */}
              {disabled && (
                <div className="rounded-lg border border-amber-200 bg-amber-soft px-3.5 py-2.5 text-xs text-amber-accent">
                  {!aiStatus?.ai_enabled
                    ? "Global AI kill switch is OFF. Enable AI in the header to generate new drafts; existing views remain fully active."
                    : "OPENROUTER_API_KEY is not set in .env. Add a key to enable live drafting (all dashboards and tests work without it)."}
                </div>
              )}

              <div className="space-y-3">
                <div>
                  <label className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted mb-1">
                    Goal Statement
                  </label>
                  <textarea
                    value={goalStatement}
                    onChange={(e) => setGoalStatement(e.target.value)}
                    rows={3}
                    className="w-full rounded-md border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:bg-surface"
                  />
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted mb-1">
                      Competency
                    </label>
                    <input
                      value={competency}
                      onChange={(e) => setCompetency(e.target.value)}
                      className="w-full rounded-md border border-hairline bg-canvas px-3 py-2 text-xs text-ink focus:bg-surface"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold uppercase tracking-wide text-ink-muted mb-1">
                      Role Context
                    </label>
                    <input
                      value={roleContext}
                      onChange={(e) => setRoleContext(e.target.value)}
                      className="w-full rounded-md border border-hairline bg-canvas px-3 py-2 text-xs text-ink focus:bg-surface"
                    />
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleGenerate}
                  disabled={loading || goalStatement.trim().length < 5}
                  className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-ink px-4 py-2 text-sm font-medium text-white hover:bg-ink/90 disabled:opacity-50 transition-colors"
                >
                  {loading ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Running LangGraph Workflow...
                    </>
                  ) : (
                    <>
                      <Sparkles className="h-4 w-4" />
                      Generate Draft (Requires Approval)
                    </>
                  )}
                </button>
              </div>

              {errorMsg && (
                <div className="rounded-md border border-rose-200 bg-crimson-soft px-3 py-2 text-xs text-crimson-accent">
                  {errorMsg}
                </div>
              )}

              {/* Graph Result Status & Node Trace */}
              {result && (
                <div className="space-y-3 pt-1">
                  <div
                    className={`rounded-lg border px-3.5 py-2.5 text-xs ${
                      result.status === "blocked"
                        ? "border-rose-200 bg-crimson-soft text-crimson-accent"
                        : result.status === "disabled"
                        ? "border-amber-200 bg-amber-soft text-amber-accent"
                        : result.status === "error"
                        ? "border-rose-200 bg-crimson-soft text-crimson-accent"
                        : "border-emerald-200 bg-emerald-soft text-emerald-accent"
                    }`}
                  >
                    <div className="flex items-start gap-2">
                      {result.status === "blocked" && <ShieldAlert className="h-4 w-4 mt-0.5 shrink-0" />}
                      <div className="space-y-1">
                        <div className="font-semibold uppercase tracking-wide text-[10px]">
                          Status: {approvedRecord ? "Approved" : result.status}
                          {result.iterations_used > 0 && ` · Passes: ${result.iterations_used}`}
                        </div>
                        <p className="leading-snug">{result.message}</p>
                      </div>
                    </div>
                  </div>

                  {/* Real LangGraph node execution path */}
                  {result.node_trace.length > 0 && (
                    <div className="rounded-md border border-hairline bg-canvas p-2.5">
                      <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted mb-1.5">
                        LangGraph Execution Trace
                      </div>
                      <div className="flex flex-wrap items-center gap-1 font-mono text-[10px] text-ink-secondary">
                        {result.node_trace.map((node, idx) => (
                          <span key={`${node}-${idx}`} className="inline-flex items-center gap-1">
                            <span className="rounded border border-hairline bg-surface px-1.5 py-0.5">
                              {node}
                            </span>
                            {idx < result.node_trace.length - 1 && <span>→</span>}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Inline Editable Draft + Human Sign-Off */}
              {result?.draft && editableLevels && (
                <div className="space-y-3 rounded-lg border border-hairline bg-canvas/50 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                        approvedRecord
                          ? "border-emerald-200 bg-emerald-soft text-emerald-accent"
                          : "border-amber-200 bg-amber-soft text-amber-accent"
                      }`}
                    >
                      {approvedRecord ? (
                        <>
                          <CheckCircle2 className="h-3 w-3" />
                          Approved
                        </>
                      ) : (
                        "Draft — Human Sign-Off Required"
                      )}
                    </span>
                    <span className="text-[10px] text-ink-muted num">{result.draft.draft_id}</span>
                  </div>

                  {LEVEL_FIELDS.map(({ key, label }) => (
                    <div key={key}>
                      <label className="block text-[11px] font-medium text-ink-muted mb-1">
                        {label}
                      </label>
                      <textarea
                        rows={2}
                        disabled={Boolean(approvedRecord)}
                        value={String(editableLevels[key] ?? "")}
                        onChange={(e) =>
                          setEditableLevels((prev) =>
                            prev ? { ...prev, [key]: e.target.value } : prev
                          )
                        }
                        className="w-full rounded border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink disabled:bg-canvas"
                      />
                    </div>
                  ))}

                  {approvedRecord ? (
                    <div className="rounded-md border border-emerald-200 bg-emerald-soft px-3 py-2 text-xs text-emerald-accent">
                      Approved by <strong>{approvedRecord.approved_by}</strong> at{" "}
                      <span className="num">{approvedRecord.approved_at}</span>
                      {approvedRecord.edited_by_human ? " (edited inline before approval)" : ""}.
                    </div>
                  ) : (
                    <div className="flex items-end gap-2 pt-1">
                      <div className="flex-1">
                        <label className="block text-[10px] font-semibold uppercase tracking-wide text-ink-muted mb-1">
                          Approver Name / Coach ID
                        </label>
                        <input
                          value={approverName}
                          onChange={(e) => setApproverName(e.target.value)}
                          placeholder="e.g. Coach Amal (C01)"
                          className="w-full rounded-md border border-hairline bg-surface px-2.5 py-1.5 text-xs text-ink"
                        />
                      </div>
                      <button
                        type="button"
                        onClick={handleApprove}
                        disabled={approving || !approverName.trim()}
                        className="inline-flex items-center gap-1.5 rounded-md bg-emerald-accent px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-accent/90 disabled:opacity-50 transition-colors"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {approving ? "Saving..." : "Approve"}
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
