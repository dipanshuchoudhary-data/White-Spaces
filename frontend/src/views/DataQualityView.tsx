import { motion } from "framer-motion";
import { FileWarning, Filter, Search } from "lucide-react";
import { useMemo, useState } from "react";
import type { DataQualityResponse } from "../types";

interface DataQualityViewProps {
  data: DataQualityResponse;
}

export function DataQualityView({ data }: DataQualityViewProps) {
  const [query, setQuery] = useState("");
  const [dispositionFilter, setDispositionFilter] = useState<string>("All");
  const [fileFilter, setFileFilter] = useState<string>("All");

  const filteredIssues = useMemo(() => {
    const q = query.trim().toLowerCase();
    return data.issues.filter((i) => {
      if (dispositionFilter !== "All" && i.disposition !== dispositionFilter) return false;
      if (fileFilter !== "All" && i.file_name !== fileFilter) return false;
      if (!q) return true;
      return (
        i.record_id.toLowerCase().includes(q) ||
        i.file_name.toLowerCase().includes(q) ||
        i.field.toLowerCase().includes(q) ||
        i.raw_value.toLowerCase().includes(q) ||
        i.reason.toLowerCase().includes(q)
      );
    });
  }, [data.issues, query, dispositionFilter, fileFilter]);

  const { summary } = data;

  return (
    <motion.div
      key="data-quality"
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="space-y-6"
    >
      {/* Summary Strip */}
      <section className="grid grid-cols-2 lg:grid-cols-5 gap-3 text-start">
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
            Raw CSV Rows
          </div>
          <div className="mt-1 text-2xl font-semibold text-ink num">{summary.total_raw_rows}</div>
          <div className="text-[11px] text-ink-muted">4 files (untouched)</div>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
            Valid Rows Used
          </div>
          <div className="mt-1 text-2xl font-semibold text-emerald-accent num">
            {summary.valid_rows}
          </div>
          <div className="text-[11px] text-ink-muted">Clean runtime store</div>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
            Blocked Rows
          </div>
          <div className="mt-1 text-2xl font-semibold text-crimson-accent num">
            {summary.blocked_rows}
          </div>
          <div className="text-[11px] text-ink-muted">Excluded from math</div>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
            Flagged Rows
          </div>
          <div className="mt-1 text-2xl font-semibold text-amber-accent num">
            {summary.flagged_rows}
          </div>
          <div className="text-[11px] text-ink-muted">Kept with warning</div>
        </div>
        <div className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-ink-muted">
            Corrected w/ Note
          </div>
          <div className="mt-1 text-2xl font-semibold text-ink num">{summary.corrected_rows}</div>
          <div className="text-[11px] text-ink-muted">Normalized safely</div>
        </div>
      </section>

      {/* Per-File Breakdown */}
      <section className="rounded-xl border border-hairline bg-surface p-4 shadow-card">
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 text-start">
          {Object.entries(summary.by_file).map(([fname, counts]) => (
            <div key={fname} className="rounded-lg border border-hairline bg-canvas p-3">
              <div className="font-mono text-xs font-semibold text-ink">{fname}</div>
              <div className="mt-1.5 flex items-center justify-between text-[11px] text-ink-secondary num">
                <span>
                  {counts.valid}/{counts.raw} valid
                </span>
                <span className={counts.blocked > 0 ? "text-crimson-accent font-medium" : "text-ink-muted"}>
                  {counts.blocked} blocked
                </span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Filterable Data Issues Table */}
      <section className="rounded-xl border border-hairline bg-surface shadow-card overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-hairline px-5 py-3.5">
          <div className="flex items-center gap-2 text-start">
            <FileWarning className="h-4 w-4 text-amber-accent" />
            <h2 className="text-sm font-semibold text-ink">
              Immutable Data Issues Log ({filteredIssues.length} of {summary.total_issues})
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="h-3.5 w-3.5 text-ink-muted absolute start-2.5 top-1/2 -translate-y-1/2" />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search ID, field, reason..."
                className="rounded-md border border-hairline bg-canvas ps-8 pe-3 py-1.5 text-xs text-ink w-52 focus:bg-surface"
              />
            </div>
            <div className="flex items-center gap-1.5">
              <Filter className="h-3.5 w-3.5 text-ink-muted" />
              <select
                value={dispositionFilter}
                onChange={(e) => setDispositionFilter(e.target.value)}
                className="rounded-md border border-hairline bg-canvas px-2.5 py-1.5 text-xs text-ink"
              >
                <option value="All">All actions</option>
                <option value="Blocked">Blocked</option>
                <option value="Flagged">Flagged</option>
                <option value="Corrected with note">Corrected with note</option>
              </select>
              <select
                value={fileFilter}
                onChange={(e) => setFileFilter(e.target.value)}
                className="rounded-md border border-hairline bg-canvas px-2.5 py-1.5 text-xs text-ink"
              >
                <option value="All">All files</option>
                <option value="coaches.csv">coaches.csv</option>
                <option value="coachees.csv">coachees.csv</option>
                <option value="goals.csv">goals.csv</option>
                <option value="sessions.csv">sessions.csv</option>
              </select>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-xs text-start">
            <thead className="bg-canvas text-[10px] font-semibold uppercase tracking-wide text-ink-muted border-b border-hairline">
              <tr>
                <th className="px-4 py-2.5 text-start">File : Line</th>
                <th className="px-4 py-2.5 text-start">Record</th>
                <th className="px-4 py-2.5 text-start">Field &amp; Raw Value</th>
                <th className="px-4 py-2.5 text-start">Issue</th>
                <th className="px-4 py-2.5 text-start">Action</th>
                <th className="px-4 py-2.5 text-start">Impact on Metrics</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-hairline">
              {filteredIssues.map((issue) => (
                <tr key={issue.issue_id} className="hover:bg-canvas/50 transition-colors align-top">
                  <td className="px-4 py-3 num font-medium text-ink whitespace-nowrap">
                    {issue.file_name}:{issue.csv_row}
                  </td>
                  <td className="px-4 py-3 num font-semibold text-ink whitespace-nowrap">
                    {issue.record_id}
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-mono text-[11px] text-ink-muted">{issue.field}</div>
                    <div className="font-mono text-[11px] text-ink break-words">
                      {issue.raw_value === "" ? "<blank>" : issue.raw_value}
                      {issue.normalized_value && (
                        <span className="text-emerald-accent"> → {issue.normalized_value}</span>
                      )}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-ink-secondary max-w-xs leading-snug">
                    {issue.reason}
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap">
                    <span
                      className={`inline-block rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${
                        issue.disposition === "Blocked"
                          ? "border-rose-200 bg-crimson-soft text-crimson-accent"
                          : issue.disposition === "Corrected with note"
                          ? "border-slate-300 bg-slate-100 text-ink-secondary"
                          : "border-amber-200 bg-amber-soft text-amber-accent"
                      }`}
                    >
                      {issue.disposition}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-ink-secondary max-w-xs leading-snug">
                    {issue.metric_impact}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </motion.div>
  );
}
