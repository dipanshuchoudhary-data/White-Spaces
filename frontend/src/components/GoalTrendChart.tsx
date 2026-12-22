import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { GoalTrendPoint } from "../types";

interface GoalTrendChartProps {
  trend: GoalTrendPoint[];
  baselineRating: number | null;
}

export function GoalTrendChart({ trend, baselineRating }: GoalTrendChartProps) {
  const chartData = trend.map((pt) => ({
    date: pt.session_date.slice(5), // MM-DD
    fullDate: pt.session_date,
    sessionId: pt.session_id,
    rating: pt.gas_rating,
    commitments: `${pt.commitments_kept}/${pt.commitments_made}`,
    normalized: pt.normalized,
  }));

  if (chartData.length === 0) {
    return (
      <div className="flex h-44 items-center justify-center rounded-lg border border-dashed border-hairline bg-canvas px-4 text-center text-xs text-ink-muted">
        No valid post-baseline sessions recorded yet.
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-hairline bg-canvas/60 p-3">
      <div className="flex items-center justify-between mb-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
          Session Rating Trend
        </span>
        {baselineRating !== null && (
          <span className="text-[11px] text-ink-muted num">
            Baseline: {baselineRating > 0 ? `+${baselineRating}` : baselineRating}
          </span>
        )}
      </div>
      <div className="h-44 w-full" dir="ltr">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData} margin={{ top: 10, right: 12, bottom: 4, left: -18 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false} />
            <XAxis
              dataKey="date"
              tick={{ fontSize: 11, fill: "#64748B", fontFamily: "JetBrains Mono" }}
              axisLine={{ stroke: "#E2E8F0" }}
              tickLine={false}
            />
            <YAxis
              domain={[-2, 2]}
              ticks={[-2, -1, 0, 1, 2]}
              tickFormatter={(v: number) => (v > 0 ? `+${v}` : String(v))}
              tick={{ fontSize: 11, fill: "#64748B", fontFamily: "JetBrains Mono" }}
              axisLine={false}
              tickLine={false}
            />
            <ReferenceLine y={0} stroke="#047857" strokeDasharray="4 4" strokeOpacity={0.55} />
            {baselineRating !== null && (
              <ReferenceLine
                y={baselineRating}
                stroke="#94A3B8"
                strokeDasharray="2 3"
                strokeOpacity={0.7}
              />
            )}
            <Tooltip
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const d = payload[0].payload as (typeof chartData)[number];
                return (
                  <div className="rounded-lg border border-hairline bg-surface px-3 py-2 text-xs shadow-sm">
                    <div className="font-semibold text-ink num">
                      {d.sessionId} · {d.fullDate}
                    </div>
                    <div className="mt-1 text-ink-secondary">
                      GAS rating:{" "}
                      <span className="font-semibold text-emerald-accent num">
                        {d.rating > 0 ? `+${d.rating}` : d.rating}
                      </span>
                    </div>
                    <div className="text-ink-secondary">
                      Commitments: <span className="num">{d.commitments}</span>
                    </div>
                    {d.normalized && (
                      <div className="mt-1 text-[10px] font-medium text-amber-accent">
                        Date/flag normalized from CSV
                      </div>
                    )}
                  </div>
                );
              }}
            />
            <Line
              type="monotone"
              dataKey="rating"
              stroke="#047857"
              strokeWidth={2}
              dot={{ r: 4, fill: "#047857", strokeWidth: 2, stroke: "#FFFFFF" }}
              activeDot={{ r: 6, fill: "#047857", stroke: "#ECFDF5", strokeWidth: 3 }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
