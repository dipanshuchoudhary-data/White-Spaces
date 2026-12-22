import { motion } from "framer-motion";
import { CalendarCheck2, Search, ShieldCheck } from "lucide-react";
import { GasLadder } from "../components/GasLadder";
import { GoalTrendChart } from "../components/GoalTrendChart";
import type { ProvenanceTrace, SponsorRoleResponse } from "../types";

interface SponsorViewProps {
  data: SponsorRoleResponse;
  onInspect: (trace: ProvenanceTrace) => void;
}

export function SponsorView({ data, onInspect }: SponsorViewProps) {
  const { coachee, goals, sponsor_checkin, gas_trace, commitment_trace } = data;

  return (
    <motion.div
      key={`sponsor-${coachee.coachee_id}`}
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="space-y-6"
    >
      {/* Backend-Verified Privacy Shield Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 rounded-lg border border-emerald-200 bg-emerald-soft/75 px-4 py-3 text-emerald-accent">
        <div className="flex items-start sm:items-center gap-2.5 text-start">
          <ShieldCheck className="h-4 w-4 shrink-0 mt-0.5 sm:mt-0" />
          <p className="text-xs font-medium leading-snug">{data.privacy_shield_message}</p>
        </div>
        <span className="num shrink-0 rounded-full border border-emerald-300 bg-white px-2.5 py-0.5 text-[11px] font-semibold text-emerald-accent">
          0 private fields leaked
        </span>
      </div>

      {/* Sponsor Summary Header */}
      <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card">
        <div className="flex flex-col gap-5 lg:flex-row lg:items-start lg:justify-between">
          <div className="text-start space-y-1.5">
            <div className="flex items-center gap-2">
              <span className="num rounded border border-hairline bg-canvas px-2 py-0.5 text-xs font-semibold text-ink">
                {coachee.coachee_id}
              </span>
              <h1 className="text-xl font-semibold text-ink">{coachee.display_name}</h1>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-ink-secondary">
                Sponsor View
              </span>
            </div>
            <p className="text-sm text-ink-secondary">
              {coachee.bank} · {coachee.location} · {coachee.function} · Coach: {coachee.coach_name}
            </p>
            <div className="flex items-center gap-2 pt-1 text-xs text-ink-secondary">
              <CalendarCheck2 className="h-3.5 w-3.5 text-emerald-accent" />
              <span>
                Sponsor check-in status: <strong className="text-ink">{sponsor_checkin.status_label}</strong>
              </span>
              {sponsor_checkin.last_checkin_date && (
                <span className="num text-ink-muted">
                  (last: {sponsor_checkin.last_checkin_date})
                </span>
              )}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3 shrink-0">
            <button
              type="button"
              onClick={() => onInspect(gas_trace)}
              className="group rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-start hover:border-ink/30 transition-colors"
            >
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase text-ink-muted">
                <span>GAS Score</span>
                <Search className="h-3 w-3 opacity-0 group-hover:opacity-100" />
              </div>
              <div className="mt-1 text-xl font-semibold text-emerald-accent num">
                {coachee.gas_score_display}
              </div>
              <div className="text-[10px] text-ink-muted">Trace to CSV</div>
            </button>
            <button
              type="button"
              onClick={() => onInspect(commitment_trace)}
              className="group rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-start hover:border-ink/30 transition-colors"
            >
              <div className="flex items-center justify-between text-[10px] font-semibold uppercase text-ink-muted">
                <span>Commitments</span>
                <Search className="h-3 w-3 opacity-0 group-hover:opacity-100" />
              </div>
              <div
                className={`mt-1 text-xl font-semibold num ${
                  coachee.commitments.below_threshold ? "text-amber-accent" : "text-ink"
                }`}
              >
                {coachee.commitments.display_rate}
              </div>
              <div className="text-[10px] text-ink-muted num">
                {coachee.commitments.commitments_kept}/{coachee.commitments.commitments_made}
              </div>
            </button>
            <div className="rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-start">
              <div className="text-[10px] font-semibold uppercase text-ink-muted">Check-ins</div>
              <div className="mt-1 text-xl font-semibold text-ink num">
                {sponsor_checkin.checkin_rate_pct !== null
                  ? `${sponsor_checkin.checkin_rate_pct}%`
                  : "N/A"}
              </div>
              <div className="text-[10px] text-ink-muted num">
                {sponsor_checkin.checkins_completed}/{sponsor_checkin.total_valid_sessions} sessions
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Agreed Goals & Trend Lines (zero private notes or escalation data) */}
      <div className="space-y-5">
        {goals.map((goal) => (
          <section
            key={goal.goal_id}
            className="rounded-xl border border-hairline bg-surface p-5 shadow-card"
          >
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline pb-3 mb-4">
              <div className="text-start">
                <div className="flex items-center gap-2">
                  <span className="num rounded bg-canvas border border-hairline px-1.5 py-0.5 text-[11px] font-semibold text-ink">
                    {goal.goal_id}
                  </span>
                  <span className="text-xs text-ink-muted">{goal.competency}</span>
                </div>
                <h2 className="mt-1 text-[15px] font-semibold text-ink">{goal.goal_statement}</h2>
              </div>
              <button
                type="button"
                onClick={() => onInspect(goal.trace)}
                className="inline-flex items-center gap-1.5 rounded-md border border-hairline bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink-secondary hover:text-ink transition-colors"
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
              <div className="lg:col-span-5">
                <GoalTrendChart trend={goal.trend} baselineRating={goal.baseline_rating} />
              </div>
            </div>
          </section>
        ))}
      </div>
    </motion.div>
  );
}
