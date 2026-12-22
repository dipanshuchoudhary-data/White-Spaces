import { motion } from "framer-motion";
import { Calculator, Search } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { CohortSplitRow, PartnerRoleResponse, ProvenanceTrace } from "../types";

interface PartnerViewProps {
  data: PartnerRoleResponse;
  onInspect: (trace: ProvenanceTrace) => void;
}

const DISPLAY_LABEL_MAP: Record<string, string> = {
  None: "Non-National",
  "Non-finance": "Non-Finance",
};

function formatCohortLabel(raw: string): string {
  return DISPLAY_LABEL_MAP[raw] ?? raw;
}

function SplitCard({
  title,
  subtitle,
  rows,
  onInspect,
}: {
  title: string;
  subtitle: string;
  rows: CohortSplitRow[];
  onInspect: (trace: ProvenanceTrace) => void;
}) {
  const minMean = rows.reduce((acc, r) => Math.min(acc, r.mean_gas ?? 0), 0);
  const hasNegative = minMean < 0;
  const xMin = hasNegative ? Math.max(-2, Math.floor(minMean)) : 0;
  const xTicks = hasNegative
    ? Array.from({ length: 2 - xMin + 1 }, (_, i) => xMin + i)
    : [0, 0.5, 1, 1.5, 2];

  const chartData = rows.map((r) => {
    const label = formatCohortLabel(r.group_name);
    return {
      name: `${label} (n=${r.n})`,
      displayLabel: label,
      rawLabel: r.group_name,
      mean: r.mean_gas ?? 0,
      n: r.n,
      smallN: r.n < 5,
      zeroPct: r.at_or_above_zero_display,
      trace: r.trace,
    };
  });

  return (
    <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card space-y-4">
      <div className="text-start flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-ink">{title}</h2>
          <p className="text-xs text-ink-muted">{subtitle}</p>
        </div>
        <span className="num text-[10px] font-medium text-ink-muted whitespace-nowrap rounded border border-hairline bg-canvas px-2 py-0.5">
          {hasNegative
            ? `Axis: ${xMin} to +2 (full scale: −2 to +2)`
            : "Axis zoomed to 0–2 (full GAS scale: −2 to +2)"}
        </span>
      </div>

      <div className="h-44 w-full" dir="ltr">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chartData} layout="vertical" margin={{ top: 4, right: 20, bottom: 4, left: 10 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" horizontal={false} />
            <XAxis
              type="number"
              domain={[xMin, 2]}
              ticks={xTicks}
              tick={{ fontSize: 11, fill: "#64748B", fontFamily: "JetBrains Mono" }}
              axisLine={{ stroke: "#E2E8F0" }}
              tickLine={false}
            />
            <YAxis
              type="category"
              dataKey="name"
              width={148}
              tick={{ fontSize: 11, fill: "#334155" }}
              axisLine={false}
              tickLine={false}
            />
            <ReferenceLine x={0} stroke="#64748B" strokeWidth={hasNegative ? 1.5 : 1} />
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as (typeof chartData)[number];
                return (
                  <div className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs shadow-sm">
                    <div className="font-semibold text-ink flex items-center gap-1.5">
                      <span>{d.name}</span>
                      {d.smallN && (
                        <span className="rounded border border-amber-200 bg-amber-soft px-1.5 py-0 text-[10px] font-medium text-amber-accent">
                          small n
                        </span>
                      )}
                    </div>
                    <div className="mt-1 text-ink-secondary">
                      Mean GAS:{" "}
                      <span
                        className={`num font-semibold ${
                          d.mean < 0 ? "text-crimson-accent" : "text-emerald-accent"
                        }`}
                      >
                        {d.mean.toFixed(2)}
                      </span>
                    </div>
                    <div className="text-ink-secondary">
                      Share at 0+: <span className="num">{d.zeroPct}</span>
                    </div>
                    {d.rawLabel !== d.displayLabel && (
                      <div className="mt-0.5 text-[10px] text-ink-muted">
                        CSV value: <span className="font-mono">{d.rawLabel}</span>
                      </div>
                    )}
                  </div>
                );
              }}
            />
            <Bar dataKey="mean" radius={[0, 4, 4, 0]} barSize={22}>
              {chartData.map((entry, idx) => (
                <Cell
                  key={`${entry.name}-${idx}`}
                  fill={entry.mean < 0 ? "#BE123C" : "#047857"}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="divide-y divide-hairline border-t border-hairline pt-1">
        {rows.map((r) => {
          const displayLabel = formatCohortLabel(r.group_name);
          const isSmallN = r.n < 5;
          const isNegative = (r.mean_gas ?? 0) < 0;
          return (
            <button
              key={r.group_name}
              type="button"
              onClick={() => onInspect(r.trace)}
              className="group w-full py-2 flex items-center justify-between gap-3 text-xs hover:bg-canvas/70 px-1.5 rounded transition-colors text-start"
            >
              <span className="font-medium text-ink flex items-center gap-1.5 min-w-0">
                <span className="truncate">{displayLabel}</span>
                <span className="num text-ink-muted shrink-0">(n={r.n})</span>
                {isSmallN && (
                  <span
                    title="Small sample size (n < 5) — interpret cautiously"
                    className="shrink-0 rounded-full border border-amber-200 bg-amber-soft px-1.5 py-0 text-[10px] font-medium text-amber-accent whitespace-nowrap"
                  >
                    small n
                  </span>
                )}
              </span>
              <div className="flex items-center gap-3.5 num shrink-0 whitespace-nowrap">
                <span
                  className={`font-semibold ${
                    isNegative ? "text-crimson-accent" : "text-emerald-accent"
                  }`}
                >
                  {r.mean_gas_display}
                </span>
                <span className="text-ink-secondary whitespace-nowrap">
                  {r.at_or_above_zero_display} at 0+
                </span>
                <Search className="h-3 w-3 text-ink-muted group-hover:text-ink transition-colors" />
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}

export function PartnerView({ data, onInspect }: PartnerViewProps) {
  return (
    <motion.div
      key="partner-view"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="space-y-6"
    >
      {/* Executive Headline KPIs (Restrained — max 4 cards) */}
      <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <button
          type="button"
          onClick={() => onInspect(data.gas_trace)}
          className="group rounded-xl border border-hairline bg-surface p-5 text-start shadow-card hover:border-ink/40 hover:bg-canvas/40 transition-colors"
        >
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            <span>Portfolio Mean GAS</span>
            <Search className="h-3.5 w-3.5 text-ink-muted/70 group-hover:text-ink transition-colors" />
          </div>
          <div
            className={`mt-2 text-3xl font-semibold num ${
              (data.mean_gas ?? 0) < 0 ? "text-crimson-accent" : "text-emerald-accent"
            }`}
          >
            {data.mean_gas_display}
          </div>
          <div className="mt-1 text-xs text-ink-muted num flex items-center gap-1.5">
            <span>n={data.eligible_coachees} eligible coachees</span>
            <span>·</span>
            <span className="font-sans font-medium text-ink-secondary underline decoration-dotted underline-offset-2 group-hover:text-ink group-hover:decoration-solid">
              Trace
            </span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onInspect(data.share_zero_plus_trace)}
          className="group rounded-xl border border-hairline bg-surface p-5 text-start shadow-card hover:border-ink/40 hover:bg-canvas/40 transition-colors"
        >
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            <span>Share at GAS ≥ 0</span>
            <Search className="h-3.5 w-3.5 text-ink-muted/70 group-hover:text-ink transition-colors" />
          </div>
          <div className="mt-2 text-3xl font-semibold text-ink num">
            {data.at_or_above_zero_display}
          </div>
          <div className="mt-1 text-xs text-ink-muted num flex items-center gap-1.5">
            <span>
              {data.at_or_above_zero_count} / {data.eligible_coachees} coachees
            </span>
            <span>·</span>
            <span className="font-sans font-medium text-ink-secondary underline decoration-dotted underline-offset-2 group-hover:text-ink group-hover:decoration-solid">
              Trace
            </span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onInspect(data.commitment_trace)}
          className="group rounded-xl border border-hairline bg-surface p-5 text-start shadow-card hover:border-ink/40 hover:bg-canvas/40 transition-colors"
        >
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            <span>Commitment Hit Rate</span>
            <Search className="h-3.5 w-3.5 text-ink-muted/70 group-hover:text-ink transition-colors" />
          </div>
          <div className="mt-2 text-3xl font-semibold text-ink num">
            {data.overall_commitment_rate_display}
          </div>
          <div className="mt-1 text-xs text-ink-muted num flex items-center gap-1.5">
            <span>{data.total_valid_sessions} valid sessions</span>
            <span>·</span>
            <span className="font-sans font-medium text-ink-secondary underline decoration-dotted underline-offset-2 group-hover:text-ink group-hover:decoration-solid">
              Trace
            </span>
          </div>
        </button>

        <button
          type="button"
          onClick={() => onInspect(data.scope_trace)}
          className="group rounded-xl border border-hairline bg-surface p-5 text-start shadow-card hover:border-ink/40 hover:bg-canvas/40 transition-colors"
        >
          <div className="flex items-center justify-between text-[11px] font-semibold uppercase tracking-wide text-ink-muted">
            <span>Valid Scope</span>
            <Search className="h-3.5 w-3.5 text-ink-muted/70 group-hover:text-ink transition-colors" />
          </div>
          <div className="mt-2 text-3xl font-semibold text-ink num">
            {data.total_valid_coachees}
          </div>
          <div className="mt-1 text-xs text-ink-muted num flex items-center gap-1.5">
            <span>{data.total_valid_goals} valid goals</span>
            <span>·</span>
            <span className="font-sans font-medium text-ink-secondary underline decoration-dotted underline-offset-2 group-hover:text-ink group-hover:decoration-solid">
              Trace
            </span>
          </div>
        </button>
      </section>

      {/* On-Screen GAS Formula Card */}
      <section className="rounded-xl border border-hairline bg-surface p-4 shadow-card flex flex-col md:flex-row md:items-start gap-4 text-start">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-hairline bg-canvas text-ink">
          <Calculator className="h-4 w-4" />
        </div>
        <div className="space-y-1 text-xs leading-relaxed">
          <div className="font-semibold text-ink">GAS Calculation Formula &amp; Data Rule</div>
          <p className="font-mono text-ink-secondary">{data.gas_formula_card.formula}</p>
          <p className="text-ink-muted">
            {data.gas_formula_card.baseline_rule} · Scale: {data.gas_formula_card.scale}
          </p>
          <p className="num font-medium text-ink-secondary">{data.gas_formula_card.valid_counts}</p>
        </div>
      </section>

      {/* Executive BFSI Splits (Finance vs Non-Finance & Nationalisation Track) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <SplitCard
          title="Role Type Split (Finance vs. Non-Finance)"
          subtitle="Sample sizes (n) displayed on every bar; click any row to inspect CSV sources."
          rows={data.role_type_splits}
          onInspect={onInspect}
        />
        <SplitCard
          title="Nationalisation Track Split"
          subtitle="UAE Emiratisation, KSA Saudisation, and Non-National cohorts (small n flagged)."
          rows={data.nationalisation_splits}
          onInspect={onInspect}
        />
      </div>

      {/* Coach Capacity & Non-Sensitive Operational Flags */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card space-y-3 text-start">
          <h2 className="text-sm font-semibold text-ink">Coach Caseload Capacity</h2>
          <div className="space-y-3">
            {data.coach_capacity.map((c) => (
              <button
                key={c.coach_id}
                type="button"
                onClick={() => onInspect(c.trace)}
                className="w-full text-start space-y-1.5 group"
              >
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-ink">
                    {c.coach_name} <span className="num text-ink-muted">({c.coach_id})</span>
                  </span>
                  <span
                    className={`num font-semibold whitespace-nowrap ${
                      c.over_capacity ? "text-amber-accent" : "text-emerald-accent"
                    }`}
                  >
                    {c.utilization_display}
                  </span>
                </div>
                <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${
                      c.over_capacity ? "bg-amber-accent" : "bg-emerald-accent"
                    }`}
                    style={{ width: `${Math.min(100, c.utilization_pct)}%` }}
                  />
                </div>
              </button>
            ))}
          </div>
        </section>

        <section className="rounded-xl border border-hairline bg-surface p-5 shadow-card space-y-3 text-start">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-ink">Aggregated Operational Flags</h2>
            <span className="text-[10px] font-medium text-ink-muted">
              No notes or wellbeing data
            </span>
          </div>
          <div className="divide-y divide-hairline">
            {data.non_sensitive_flag_counts.map((f) => (
              <button
                key={f.flag_type}
                type="button"
                onClick={() => onInspect(f.trace)}
                className="w-full py-2.5 flex items-center justify-between gap-3 text-start hover:bg-canvas/70 rounded px-1.5 transition-colors"
              >
                <div>
                  <div className="text-xs font-semibold text-ink">{f.label}</div>
                  <div className="text-[11px] text-ink-muted">{f.description}</div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <span
                    className={`num rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
                      f.count > 0
                        ? "border-amber-200 bg-amber-soft text-amber-accent"
                        : "border-emerald-200 bg-emerald-soft text-emerald-accent"
                    }`}
                  >
                    {f.count}
                  </span>
                  <Search className="h-3 w-3 text-ink-muted" />
                </div>
              </button>
            ))}
          </div>
        </section>
      </div>
    </motion.div>
  );
}
