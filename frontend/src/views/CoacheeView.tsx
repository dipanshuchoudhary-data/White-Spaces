import { motion } from "framer-motion";
import { AlertCircle, Search } from "lucide-react";
import { GasLadder } from "../components/GasLadder";
import { GoalTrendChart } from "../components/GoalTrendChart";
import type { CoacheeRoleResponse, ProvenanceTrace } from "../types";

interface CoacheeViewProps {
  data: CoacheeRoleResponse;
  onInspect: (trace: ProvenanceTrace) => void;
}

export function CoacheeView({ data, onInspect }: CoacheeViewProps) {
  const { coachee, goals, gas_trace, commitment_trace } = data;

  return (
    <motion.div
      key={`coachee-${coachee.coachee_id}`}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="space-y-6"
    >
      {/* Coachee Metadata Header Card */}
      <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="space-y-2 text-start">
            <div className="flex flex-wrap items-center gap-2">
              <span className="num rounded border border-hairline bg-canvas px-2 py-0.5 text-xs font-semibold text-ink">
                {coachee.coachee_id}
              </span>
              <h1 className="text-xl font-semibold text-ink">{coachee.display_name}</h1>
              {!coachee.coach_matched && (
                <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-soft px-2.5 py-0.5 text-[11px] font-medium text-amber-accent">
                  <AlertCircle className="h-3 w-3" />
                  Unmatched Coach ({coachee.coach_id})
                </span>
              )}
            </div>
            <p className="text-sm text-ink-secondary">
              {coachee.bank} · {coachee.sub_sector} · {coachee.location} · {coachee.function}
            </p>
            <div className="flex flex-wrap gap-x-5 gap-y-1.5 pt-1 text-xs text-ink-secondary">
              <span>
                <span className="text-ink-muted">Role:</span> {coachee.role_type}
              </span>
              <span>
                <span className="text-ink-muted">Track:</span> {coachee.nationalisation_track}
              </span>
              <span>
                <span className="text-ink-muted">Coach:</span> {coachee.coach_name}
              </span>
              <span>
                <span className="text-ink-muted">Sponsor:</span> {coachee.sponsor_role}
              </span>
              <span className="num">
                <span className="font-sans text-ink-muted">Engagement:</span>{" "}
                {coachee.engagement_start} → {coachee.engagement_end}
              </span>
            </div>
          </div>

          {/* Key Clickable Provenance Metrics */}
          <div className="grid grid-cols-2 gap-3 shrink-0">
            <button
              type="button"
              onClick={() => onInspect(gas_trace)}
              className="group rounded-lg border border-hairline bg-canvas px-4 py-3 text-start hover:border-ink/30 transition-colors"
            >
              <div className="flex items-center justify-between gap-2 text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                <span>GAS Score</span>
                <Search className="h-3 w-3 opacity-0 group-hover:opacity-100 transition-opacity" />
              </div>
              <div
                className={`mt-1 text-2xl font-semibold num ${
                  coachee.meets_zero_threshold ? "text-emerald-accent" : "text-amber-accent"
                }`}
              >
                {coachee.gas_score_display}
              </div>
              <div className="text-[11px] text-ink-muted">
                {coachee.eligible_goal_count} eligible goals · Trace
              </div>
            </button>

            <button
              type="button"
              onClick={() => onInspect(commitment_trace)}
              className="group rounded-lg border border-hairline bg-canvas px-4 py-3 text-start hover:border-ink/30 transition-colors"
            >
              <div className="flex items-center justify-between gap-2 text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                <span>Commitments</span>
                <Search className="h-3 w-3 opacity-0 group-hover:opacity-100 transition-opacity" />
              </div>
              <div
                className={`mt-1 text-2xl font-semibold num ${
                  coachee.commitments.below_threshold ? "text-amber-accent" : "text-ink"
                }`}
              >
                {coachee.commitments.display_rate}
              </div>
              <div className="text-[11px] text-ink-muted num">
                {coachee.commitments.commitments_kept}/{coachee.commitments.commitments_made} kept · Trace
              </div>
            </button>
          </div>
        </div>
      </section>

      {/* Goals with Interactive Visual GAS Ladder + Recharts Trend */}
      <div className="space-y-5">
        {goals.map((goal) => (
          <section
            key={goal.goal_id}
            className="rounded-xl border border-hairline bg-surface p-5 shadow-card"
          >
            <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between border-b border-hairline pb-3.5 mb-4">
              <div className="text-start space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="num rounded bg-canvas border border-hairline px-1.5 py-0.5 text-[11px] font-semibold text-ink">
                    {goal.goal_id}
                  </span>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-ink-secondary">
                    {goal.competency}
                  </span>
                  {goal.stagnation_detected && (
                    <span className="rounded-full border border-amber-200 bg-amber-soft px-2 py-0.5 text-[11px] font-medium text-amber-accent">
                      Flat (last 3 sessions)
                    </span>
                  )}
                  {!goal.has_post_baseline_sessions && (
                    <span className="rounded-full border border-hairline bg-canvas px-2 py-0.5 text-[11px] text-ink-muted">
                      No post-baseline sessions yet
                    </span>
                  )}
                </div>
                <h2 className="text-[15px] font-semibold text-ink">{goal.goal_statement}</h2>
              </div>

              <button
                type="button"
                onClick={() => onInspect(goal.trace)}
                className="inline-flex items-center gap-1.5 self-start rounded-md border border-hairline bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink-secondary hover:border-ink/30 hover:text-ink transition-colors"
              >
                <Search className="h-3.5 w-3.5" />
                Trace
              </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
              <div className="lg:col-span-7">
                <GasLadder
                  levels={goal.levels}
                  baselineRating={goal.baseline_rating}
                  latestRating={goal.latest_rating}
                  deltaFromBaseline={goal.delta_from_baseline}
                />
              </div>
              <div className="lg:col-span-5 space-y-3">
                <GoalTrendChart trend={goal.trend} baselineRating={goal.baseline_rating} />
                <div className="grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-md border border-hairline bg-canvas p-2">
                    <div className="text-[10px] font-semibold uppercase text-ink-muted">Baseline</div>
                    <div className="mt-0.5 text-sm font-semibold num text-ink">
                      {goal.baseline_rating === null
                        ? "N/A"
                        : goal.baseline_rating > 0
                        ? `+${goal.baseline_rating}`
                        : goal.baseline_rating}
                    </div>
                  </div>
                  <div className="rounded-md border border-hairline bg-canvas p-2">
                    <div className="text-[10px] font-semibold uppercase text-ink-muted">Latest</div>
                    <div className="mt-0.5 text-sm font-semibold num text-emerald-accent">
                      {goal.latest_rating === null
                        ? "N/A"
                        : goal.latest_rating > 0
                        ? `+${goal.latest_rating}`
                        : goal.latest_rating}
                    </div>
                  </div>
                  <div className="rounded-md border border-hairline bg-canvas p-2">
                    <div className="text-[10px] font-semibold uppercase text-ink-muted">Sessions</div>
                    <div className="mt-0.5 text-sm font-semibold num text-ink">
                      {goal.valid_session_count}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </section>
        ))}
      </div>
    </motion.div>
  );
}
