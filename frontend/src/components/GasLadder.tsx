import { motion } from "framer-motion";
import { ArrowDownRight, ArrowRight, ArrowUpRight } from "lucide-react";
import type { GasLevelDescriptor } from "../types";

interface GasLadderProps {
  levels: GasLevelDescriptor[];
  baselineRating: number | null;
  latestRating: number | null;
  deltaFromBaseline: number | null;
}

export function GasLadder({
  levels,
  baselineRating,
  latestRating,
  deltaFromBaseline,
}: GasLadderProps) {
  // Display highest (+2) at top down to lowest (-2) at bottom
  const ordered = [...levels].sort((a, b) => b.score - a.score);

  const deltaLabel =
    deltaFromBaseline === null
      ? "N/A (no baseline)"
      : deltaFromBaseline > 0
      ? `+${deltaFromBaseline} vs baseline`
      : deltaFromBaseline < 0
      ? `${deltaFromBaseline} vs baseline`
      : "0 vs baseline";

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between gap-3 mb-2">
        <span className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
          GAS Outcome Ladder (-2 to +2)
        </span>
        <span
          className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] font-medium num ${
            deltaFromBaseline === null
              ? "border-hairline bg-canvas text-ink-secondary"
              : deltaFromBaseline > 0
              ? "border-emerald-200 bg-emerald-soft text-emerald-accent"
              : deltaFromBaseline < 0
              ? "border-rose-200 bg-crimson-soft text-crimson-accent"
              : "border-amber-200 bg-amber-soft text-amber-accent"
          }`}
        >
          {deltaFromBaseline !== null && deltaFromBaseline > 0 && <ArrowUpRight className="h-3 w-3" />}
          {deltaFromBaseline !== null && deltaFromBaseline < 0 && <ArrowDownRight className="h-3 w-3" />}
          {deltaFromBaseline === 0 && <ArrowRight className="h-3 w-3" />}
          {deltaLabel}
        </span>
      </div>

      <div className="divide-y divide-hairline rounded-lg border border-hairline bg-surface overflow-hidden">
        {ordered.map((lvl) => {
          const isBaseline = baselineRating === lvl.score;
          const isLatest = latestRating === lvl.score;
          const isTarget = lvl.score === 0;

          return (
            <div
              key={lvl.score}
              className={`relative flex items-start gap-3 px-3.5 py-2.5 transition-colors ${
                isLatest
                  ? "bg-emerald-soft/60"
                  : isTarget
                  ? "bg-slate-50/70"
                  : "bg-surface"
              }`}
            >
              {/* Animated accent edge bar for latest rating */}
              {isLatest && (
                <motion.span
                  layout
                  initial={{ scaleY: 0 }}
                  animate={{ scaleY: 1 }}
                  transition={{ duration: 0.22, ease: "easeOut" }}
                  className="absolute inset-y-0 start-0 w-[3px] bg-emerald-accent"
                />
              )}

              <div className="w-10 shrink-0 pt-0.5">
                <span
                  className={`num inline-flex h-6 w-9 items-center justify-center rounded text-xs font-semibold border ${
                    isLatest
                      ? "border-emerald-accent bg-emerald-accent text-white"
                      : isTarget
                      ? "border-ink/20 bg-ink text-white"
                      : "border-hairline bg-canvas text-ink-secondary"
                  }`}
                >
                  {lvl.score > 0 ? `+${lvl.score}` : lvl.score}
                </span>
              </div>

              <div className="min-w-0 flex-1 text-start">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-medium text-ink-muted">
                    {lvl.label.replace(/^[+-]?\d\s*·\s*/, "")}
                  </span>
                  {isBaseline && (
                    <motion.span
                      initial={{ opacity: 0, x: -4 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.18 }}
                      className="rounded border border-slate-300 bg-white px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-ink-secondary"
                    >
                      Baseline
                    </motion.span>
                  )}
                  {isLatest && (
                    <motion.span
                      initial={{ opacity: 0, x: 4 }}
                      animate={{ opacity: 1, x: 0 }}
                      transition={{ duration: 0.18 }}
                      className="rounded border border-emerald-300 bg-emerald-soft px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-emerald-accent"
                    >
                      Latest
                    </motion.span>
                  )}
                </div>
                <p
                  className={`mt-0.5 text-[13px] leading-snug ${
                    isLatest ? "font-medium text-ink" : "text-ink-secondary"
                  }`}
                >
                  {lvl.description}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
