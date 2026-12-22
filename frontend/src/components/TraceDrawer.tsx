import { AnimatePresence, motion } from "framer-motion";
import { AlertTriangle, FileSpreadsheet, X } from "lucide-react";
import type { ProvenanceTrace } from "../types";

interface TraceDrawerProps {
  trace: ProvenanceTrace | null;
  onClose: () => void;
}

export function TraceDrawer({ trace, onClose }: TraceDrawerProps) {
  return (
    <AnimatePresence>
      {trace && (
        <>
          <motion.div
            key="trace-backdrop"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.16 }}
            onClick={onClose}
            className="fixed inset-0 z-40 bg-ink/20 backdrop-blur-[1px]"
          />
          <motion.aside
            key="trace-panel"
            role="dialog"
            aria-label="Trace to CSV Inspector"
            initial={{ opacity: 0, x: 24 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: 24 }}
            transition={{ duration: 0.2, ease: "easeOut" }}
            className="fixed inset-y-0 end-0 z-50 flex w-full max-w-md flex-col border-s border-hairline bg-surface shadow-drawer"
          >
            <div className="flex items-start justify-between gap-3 border-b border-hairline px-5 py-4">
              <div className="min-w-0 text-start">
                <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  <FileSpreadsheet className="h-3.5 w-3.5" />
                  Trace to CSV
                </div>
                <h2 className="mt-1 text-base font-semibold text-ink truncate">
                  {trace.label}
                </h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close inspector"
                className="rounded-md p-1.5 text-ink-muted hover:bg-canvas hover:text-ink transition-colors"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto px-5 py-4 space-y-5 text-start">
              {/* Computed value */}
              <div className="rounded-lg border border-hairline bg-canvas p-4">
                <div className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">
                  Computed Value (As of <span className="num">{trace.as_of_date}</span>)
                </div>
                <div className="mt-1 text-3xl font-semibold text-ink num">
                  {trace.display_value}
                </div>
              </div>

              {/* Formula & Calculation */}
              <div className="space-y-2">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  Formula
                </h3>
                <p className="rounded-md border border-hairline bg-canvas/70 px-3 py-2 text-xs text-ink font-mono leading-relaxed">
                  {trace.formula}
                </p>
                <div className="grid grid-cols-2 gap-2.5 pt-1">
                  <div className="rounded-md border border-hairline p-2.5">
                    <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                      Numerator
                    </div>
                    <div className="mt-1 text-xs font-medium text-ink num break-words">
                      {trace.numerator}
                    </div>
                  </div>
                  <div className="rounded-md border border-hairline p-2.5">
                    <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
                      Denominator
                    </div>
                    <div className="mt-1 text-xs font-medium text-ink num break-words">
                      {trace.denominator}
                    </div>
                  </div>
                </div>
              </div>

              {/* Handling Rule */}
              <div className="space-y-1.5">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  Handling Rule
                </h3>
                <p className="text-xs leading-relaxed text-ink-secondary">
                  {trace.handling_rule}
                </p>
              </div>

              {/* Source CSV Files & Included Row IDs */}
              <div className="space-y-2">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  Source Files &amp; Included Records ({trace.included_record_ids.length})
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {trace.source_files.map((f) => (
                    <span
                      key={f}
                      className="rounded border border-hairline bg-canvas px-2 py-0.5 text-[11px] font-mono text-ink-secondary"
                    >
                      {f}
                    </span>
                  ))}
                </div>
                <div className="max-h-36 overflow-y-auto rounded-md border border-hairline bg-canvas/50 p-2.5 flex flex-wrap gap-1">
                  {trace.included_record_ids.map((id) => (
                    <span
                      key={id}
                      className="rounded bg-white border border-hairline px-1.5 py-0.5 text-[11px] num text-ink-secondary"
                    >
                      {id}
                    </span>
                  ))}
                </div>
              </div>

              {/* Excluded / Nearby Data Issues */}
              <div className="space-y-2">
                <h3 className="text-[11px] font-semibold uppercase tracking-[0.06em] text-ink-muted">
                  Related Blocked / Flagged / Normalized Rows ({trace.excluded_issues.length})
                </h3>
                {trace.excluded_issues.length === 0 ? (
                  <p className="text-xs text-ink-muted">
                    No data quality issues touch this calculation.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {trace.excluded_issues.map((issue) => (
                      <div
                        key={issue.issue_id}
                        className="rounded-md border border-hairline bg-surface p-3 text-xs space-y-1"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink num">
                            {issue.file_name}:{issue.csv_row} · {issue.record_id}
                          </span>
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${
                              issue.disposition === "Blocked"
                                ? "border-rose-200 bg-crimson-soft text-crimson-accent"
                                : "border-amber-200 bg-amber-soft text-amber-accent"
                            }`}
                          >
                            {issue.disposition}
                          </span>
                        </div>
                        <p className="text-ink-secondary leading-snug">{issue.reason}</p>
                        <div className="flex items-start gap-1.5 text-[11px] text-ink-muted pt-0.5">
                          <AlertTriangle className="h-3 w-3 mt-0.5 shrink-0" />
                          <span>{issue.metric_impact}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </motion.aside>
        </>
      )}
    </AnimatePresence>
  );
}
