import { MotionConfig, motion } from "framer-motion";
import {
  FileWarning,
  Globe,
  Loader2,
  Power,
  Sparkles,
  UserCheck,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api } from "./api/client";
import { AiDraftDrawer } from "./components/AiDraftDrawer";
import { TraceDrawer } from "./components/TraceDrawer";
import type {
  AiStatusResponse,
  AppMetaResponse,
  CoacheeDirectoryItem,
  CoacheeRoleResponse,
  CoachRoleResponse,
  DataQualityResponse,
  PartnerRoleResponse,
  ProvenanceTrace,
  Role,
  SponsorRoleResponse,
  ViewTab,
} from "./types";
import { CoacheeView } from "./views/CoacheeView";
import { CoachView } from "./views/CoachView";
import { DataQualityView } from "./views/DataQualityView";
import { PartnerView } from "./views/PartnerView";
import { SponsorView } from "./views/SponsorView";

const ROLES: Array<{ id: Role; label: string; arLabel: string }> = [
  { id: "partner", label: "Partner", arLabel: "شريك" },
  { id: "coach", label: "Coach", arLabel: "مدرب" },
  { id: "sponsor", label: "Sponsor", arLabel: "راعي" },
  { id: "coachee", label: "Coachee", arLabel: "مستفيد" },
];

export default function App() {
  const [role, setRole] = useState<Role>("partner");
  const [tab, setTab] = useState<ViewTab>("workspace");
  const [dir, setDir] = useState<"ltr" | "rtl">("ltr");

  const [meta, setMeta] = useState<AppMetaResponse | null>(null);
  const [aiStatus, setAiStatus] = useState<AiStatusResponse | null>(null);
  const [directory, setDirectory] = useState<CoacheeDirectoryItem[]>([]);
  const [selectedCoacheeId, setSelectedCoacheeId] = useState<string>("CE01");
  const [selectedCoachId, setSelectedCoachId] = useState<string>("C01");

  const [coacheeData, setCoacheeData] = useState<CoacheeRoleResponse | null>(null);
  const [sponsorData, setSponsorData] = useState<SponsorRoleResponse | null>(null);
  const [coachData, setCoachData] = useState<CoachRoleResponse | null>(null);
  const [partnerData, setPartnerData] = useState<PartnerRoleResponse | null>(null);
  const [dqData, setDqData] = useState<DataQualityResponse | null>(null);

  const [activeTrace, setActiveTrace] = useState<ProvenanceTrace | null>(null);
  const [drafterOpen, setDrafterOpen] = useState(false);
  const [drafterCoacheeId, setDrafterCoacheeId] = useState<string | undefined>(undefined);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [togglingAi, setTogglingAi] = useState(false);

  // Sync RTL attribute on <html>
  useEffect(() => {
    document.documentElement.dir = dir;
    document.documentElement.lang = dir === "rtl" ? "ar" : "en";
  }, [dir]);

  // Initial metadata & directory load
  useEffect(() => {
    let active = true;
    async function boot() {
      try {
        const [m, ai, dirList, dq] = await Promise.all([
          api.getMeta(),
          api.getAiStatus(),
          api.getDirectory(),
          api.getDataQuality(),
        ]);
        if (!active) return;
        setMeta(m);
        setAiStatus(ai);
        setDirectory(dirList);
        setDqData(dq);
        if (dirList.length > 0 && !dirList.some((d) => d.coachee_id === selectedCoacheeId)) {
          setSelectedCoacheeId(dirList[0].coachee_id);
        }
      } catch (e) {
        if (!active) return;
        setError(e instanceof Error ? e.message : "Unable to connect to backend API.");
      }
    }
    boot();
    return () => {
      active = false;
    };
  }, []);

  // Load role-scoped data strictly from backend RBAC endpoint whenever role/selection changes
  const loadActiveView = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (tab === "data-quality") {
        const dq = await api.getDataQuality();
        setDqData(dq);
      } else if (role === "partner") {
        setPartnerData(await api.getPartnerView());
      } else if (role === "coach") {
        setCoachData(await api.getCoachView(selectedCoachId));
      } else if (role === "sponsor") {
        setSponsorData(await api.getSponsorView(selectedCoacheeId));
      } else {
        setCoacheeData(await api.getCoacheeView(selectedCoacheeId));
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load role view.");
    } finally {
      setLoading(false);
    }
  }, [tab, role, selectedCoachId, selectedCoacheeId]);

  useEffect(() => {
    loadActiveView();
  }, [loadActiveView]);

  async function handleToggleAi() {
    if (!aiStatus || togglingAi) return;
    setTogglingAi(true);
    try {
      const updated = await api.setAiKillSwitch(!aiStatus.ai_enabled);
      setAiStatus(updated);
    } finally {
      setTogglingAi(false);
    }
  }

  return (
    <MotionConfig reducedMotion="user">
      <div className="min-h-screen bg-canvas text-ink flex flex-col">
        {/* Top Executive Header */}
        <header className="sticky top-0 z-30 border-b border-hairline bg-surface/95 backdrop-blur">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
            <div className="flex flex-wrap items-center justify-between gap-3 py-3">
              {/* Brand */}
              <div className="flex items-center gap-3 text-start">
                <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-ink text-white text-xs font-bold tracking-tight">
                  WS
                </div>
                <div>
                  <div className="text-sm font-semibold leading-tight text-ink">
                    {dir === "rtl" ? "وايت سبيسز · متابعة التدريب 1:1" : "White Spaces · Coaching Tracker"}
                  </div>
                  <div className="text-[11px] text-ink-muted leading-tight">
                    Tool A · BFSI GAS Pathway · As of{" "}
                    <span className="num font-medium text-ink-secondary">
                      {meta?.as_of_date ?? "2026-12-10"}
                    </span>
                  </div>
                </div>
              </div>

              {/* 4-Role Switcher with shared-element layoutId sliding pill */}
              <nav
                aria-label="Role Switcher"
                className="flex items-center rounded-lg border border-hairline bg-canvas p-1"
              >
                {ROLES.map((r) => {
                  const active = tab === "workspace" && role === r.id;
                  return (
                    <button
                      key={r.id}
                      type="button"
                      onClick={() => {
                        setRole(r.id);
                        setTab("workspace");
                      }}
                      className={`relative rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                        active ? "text-ink" : "text-ink-muted hover:text-ink-secondary"
                      }`}
                    >
                      {active && (
                        <motion.span
                          layoutId="role-pill"
                          transition={{ type: "spring", stiffness: 500, damping: 38 }}
                          className="absolute inset-0 rounded-md bg-surface shadow-sm border border-hairline"
                        />
                      )}
                      <span className="relative z-10">{dir === "rtl" ? r.arLabel : r.label}</span>
                    </button>
                  );
                })}
              </nav>

              {/* Header Controls: Data Issues Tab, AI Kill Switch, RTL Toggle */}
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setTab(tab === "data-quality" ? "workspace" : "data-quality")}
                  className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    tab === "data-quality"
                      ? "border-ink bg-ink text-white"
                      : "border-hairline bg-canvas text-ink-secondary hover:border-ink/30 hover:text-ink"
                  }`}
                >
                  <FileWarning className="h-3.5 w-3.5" />
                  <span>{dir === "rtl" ? "جودة البيانات" : "Data Issues"}</span>
                  {dqData && (
                    <span
                      className={`num rounded-full px-1.5 py-0 text-[10px] font-semibold ${
                        tab === "data-quality"
                          ? "bg-white/20 text-white"
                          : "bg-amber-soft text-amber-accent"
                      }`}
                    >
                      {dqData.summary.total_issues}
                    </span>
                  )}
                </button>

                {/* Global AI Kill Switch */}
                <button
                  type="button"
                  onClick={handleToggleAi}
                  disabled={togglingAi}
                  title="Global AI kill switch (controls all AI generation endpoints)"
                  className={`inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors whitespace-nowrap ${
                    aiStatus?.ai_enabled
                      ? aiStatus.key_configured
                        ? "border-emerald-200 bg-emerald-soft text-emerald-accent"
                        : "border-slate-300 bg-slate-100 text-ink"
                      : "border-hairline bg-canvas text-ink-muted"
                  }`}
                >
                  <Power className="h-3.5 w-3.5" />
                  <span className="num">
                    AI {aiStatus?.ai_enabled ? "ON" : "OFF"}
                  </span>
                </button>

                {/* Working Arabic RTL Toggle */}
                <button
                  type="button"
                  onClick={() => setDir((d) => (d === "ltr" ? "rtl" : "ltr"))}
                  title="Toggle LTR / Arabic RTL layout"
                  className="inline-flex items-center gap-1 rounded-md border border-hairline bg-canvas px-2.5 py-1.5 text-xs font-medium text-ink-secondary hover:border-ink/30 hover:text-ink transition-colors"
                >
                  <Globe className="h-3.5 w-3.5" />
                  <span className="num">{dir === "ltr" ? "RTL" : "LTR"}</span>
                </button>
              </div>
            </div>

            {/* Contextual Sub-bar (Coachee Picker + Quick Actions) */}
            {tab === "workspace" && (role === "coachee" || role === "sponsor" || role === "coach") && (
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-hairline py-2.5">
                <div className="flex items-center gap-2 text-xs text-ink-secondary">
                  {(role === "coachee" || role === "sponsor") && (
                    <>
                      <UserCheck className="h-3.5 w-3.5 text-ink-muted" />
                      <span>{dir === "rtl" ? "اختر المستفيد:" : "Viewing coachee:"}</span>
                      <select
                        value={selectedCoacheeId}
                        onChange={(e) => setSelectedCoacheeId(e.target.value)}
                        className="rounded-md border border-hairline bg-canvas px-2.5 py-1 text-xs font-medium text-ink"
                      >
                        {directory.map((item) => (
                          <option key={item.coachee_id} value={item.coachee_id}>
                            {item.coachee_id} — {item.display_name} ({item.bank}, GAS {item.gas_score_display})
                          </option>
                        ))}
                      </select>
                    </>
                  )}
                  {role === "coach" && (
                    <span className="text-xs text-ink-muted">
                      Role: <strong className="text-ink">Coach</strong> · Authorized to view caseload flags, private notes &amp; wellbeing banners.
                    </span>
                  )}
                </div>

                {role === "coach" && (
                  <button
                    type="button"
                    onClick={() => {
                      setDrafterCoacheeId(undefined);
                      setDrafterOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-md bg-ink px-3 py-1.5 text-xs font-medium text-white hover:bg-ink/90 transition-colors"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    AI GAS 5-Level Drafter
                  </button>
                )}
              </div>
            )}
          </div>
        </header>

        {/* Main Content */}
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 sm:px-6 lg:px-8 py-6">
          {error && (
            <div className="mb-5 rounded-lg border border-rose-200 bg-crimson-soft px-4 py-3 text-xs text-crimson-accent">
              {error}
            </div>
          )}

          {loading ? (
            <div className="flex h-64 items-center justify-center gap-2 text-sm text-ink-muted">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading validated data...
            </div>
          ) : tab === "data-quality" && dqData ? (
            <DataQualityView data={dqData} />
          ) : role === "partner" && partnerData ? (
            <PartnerView data={partnerData} onInspect={setActiveTrace} />
          ) : role === "coach" && coachData ? (
            <CoachView
              data={coachData}
              aiStatus={aiStatus}
              onSelectCoach={setSelectedCoachId}
              onInspect={setActiveTrace}
              onOpenGasDrafter={(ceId) => {
                setDrafterCoacheeId(ceId);
                setDrafterOpen(true);
              }}
            />
          ) : role === "sponsor" && sponsorData ? (
            <SponsorView data={sponsorData} onInspect={setActiveTrace} />
          ) : role === "coachee" && coacheeData ? (
            <CoacheeView data={coacheeData} onInspect={setActiveTrace} />
          ) : null}
        </main>

        {/* Restrained Footer */}
        <footer className="border-t border-hairline bg-surface/60 py-3">
          <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-wrap items-center justify-between gap-2 text-[11px] text-ink-muted">
            <span>
              Synthetic sample data (toolA_coaching/) · Read-only CSV ingestion
            </span>
            <span className="num">
              Model: {aiStatus?.model_name ?? "openai/gpt-4o-mini"} · {aiStatus?.status_label ?? "Checking AI"}
            </span>
          </div>
        </footer>

        {/* Slide-Over Drawers */}
        <TraceDrawer trace={activeTrace} onClose={() => setActiveTrace(null)} />
        <AiDraftDrawer
          open={drafterOpen}
          onClose={() => setDrafterOpen(false)}
          aiStatus={aiStatus}
          defaultCoacheeId={drafterCoacheeId}
        />
      </div>
    </MotionConfig>
  );
}
