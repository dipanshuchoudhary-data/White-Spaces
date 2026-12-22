import type {
  AiDraftRecord,
  AiStatusResponse,
  AiWorkflowResult,
  AppMetaResponse,
  CoacheeDirectoryItem,
  CoacheeRoleResponse,
  CoachRoleResponse,
  DataQualityResponse,
  GasLevelsPayload,
  PartnerRoleResponse,
  PrepBriefPayload,
  SponsorRoleResponse,
} from "../types";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      detail = data.message || data.detail || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getMeta: () => fetchJson<AppMetaResponse>("/api/meta"),
  getDirectory: () => fetchJson<CoacheeDirectoryItem[]>("/api/directory"),
  getCoacheeView: (coacheeId: string) =>
    fetchJson<CoacheeRoleResponse>(`/api/roles/coachee/${encodeURIComponent(coacheeId)}`),
  getSponsorView: (coacheeId: string) =>
    fetchJson<SponsorRoleResponse>(`/api/roles/sponsor/${encodeURIComponent(coacheeId)}`),
  getCoachView: (coachId?: string) =>
    fetchJson<CoachRoleResponse>(
      coachId ? `/api/roles/coach?coach_id=${encodeURIComponent(coachId)}` : "/api/roles/coach"
    ),
  getPartnerView: () => fetchJson<PartnerRoleResponse>("/api/roles/partner"),
  getDataQuality: () => fetchJson<DataQualityResponse>("/api/data-quality"),

  getAiStatus: () => fetchJson<AiStatusResponse>("/api/ai/status"),
  setAiKillSwitch: (enabled: boolean) =>
    fetchJson<AiStatusResponse>("/api/ai/kill-switch", {
      method: "POST",
      body: JSON.stringify({ enabled }),
    }),
  listDrafts: (coacheeId?: string) =>
    fetchJson<AiDraftRecord[]>(
      coacheeId ? `/api/ai/drafts?coachee_id=${encodeURIComponent(coacheeId)}` : "/api/ai/drafts"
    ),
  draftGasLevels: async (payload: {
    goal_statement: string;
    competency?: string;
    role_context?: string;
    coachee_id?: string;
  }): Promise<AiWorkflowResult> => {
    const res = await fetch("/api/ai/draft-gas-levels", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    // 403 (blocked) and 503 (disabled) return structured AiWorkflowResult bodies
    return (await res.json()) as AiWorkflowResult;
  },
  draftPrepBrief: async (payload: { coachee_id: string }): Promise<AiWorkflowResult> => {
    const res = await fetch("/api/ai/draft-prep-brief", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    return (await res.json()) as AiWorkflowResult;
  },
  approveDraft: (
    draftId: string,
    payload: {
      approved_by: string;
      gas_levels?: GasLevelsPayload;
      prep_brief?: PrepBriefPayload;
    }
  ) =>
    fetchJson<AiDraftRecord>(`/api/ai/drafts/${encodeURIComponent(draftId)}/approve`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
};
