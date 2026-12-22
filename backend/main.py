"""Thin FastAPI REST API + compiled React SPA static server.

- Explicit Pydantic v2 `response_model` annotations per role enforce privacy
  structurally on every JSON response.
- All business logic lives in `backend.data`, `backend.engine`, and `backend.ai`.
- Serves the built React bundle from `frontend/dist` with SPA fallback so page
  refreshes never 404.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.ai.workflow import run_gas_levels_workflow, run_prep_brief_workflow
from backend.config import runtime_state, settings
from backend.data.draft_store import DraftStore
from backend.data.ingestion import load_and_validate_dataset
from backend.engine.flags import build_presession_brief_facts, compute_coach_caseloads, compute_coachee_flags
from backend.engine.metrics import (
    ACTIVE_STATUS_RULE,
    BASELINE_HANDLING_RULE,
    GAS_FORMULA_SUMMARY,
    compute_coachee_metrics,
)
from backend.engine.rbac import (
    build_directory,
    project_coach_view,
    project_coachee_view,
    project_partner_view,
    project_sponsor_view,
)
from backend.models.ai import (
    AiDraftRecord,
    AiKillSwitchRequest,
    AiStatusResponse,
    AiWorkflowResult,
    ApproveDraftRequest,
    DraftStatus,
    GenerateGasDraftRequest,
    GeneratePrepBriefRequest,
)
from backend.models.domain import ValidDataset
from backend.models.responses import (
    AppMetaResponse,
    CoacheeDirectoryItem,
    CoacheeRoleResponse,
    CoachRoleResponse,
    DataQualityResponse,
    PartnerRoleResponse,
    SponsorRoleResponse,
)

app = FastAPI(
    title="White Spaces — Tool A (1:1 Coaching Pathway Tracker)",
    version="1.0.0",
    description=(
        "BFSI Executive Coaching Pathway Tracker with Goal Attainment Scaling (GAS), "
        "deterministic data validation, backend-enforced RBAC, and bounded iterative LangGraph AI."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Load validated dataset from read-only CSVs at startup
_dataset: ValidDataset = load_and_validate_dataset()
_draft_store = DraftStore()


def get_dataset() -> ValidDataset:
    return _dataset


def _ai_status_payload() -> AiStatusResponse:
    key_ok = bool((settings.openrouter_api_key or "").strip())
    enabled = runtime_state.ai_enabled
    if not enabled:
        label = "AI Off (Kill Switch)"
    elif not key_ok:
        label = "AI Unconfigured (No Key)"
    else:
        label = "AI Ready"
    return AiStatusResponse(
        ai_enabled=enabled,
        key_configured=key_ok,
        model_name=settings.openrouter_model,
        base_url=settings.openrouter_base_url,
        max_iterations=settings.ai_max_iterations,
        status_label=label,
    )


# --- Metadata & Health -------------------------------------------------------


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "as_of_date": _dataset.as_of_date.isoformat()}


@app.get("/api/meta", response_model=AppMetaResponse)
def get_meta() -> AppMetaResponse:
    return AppMetaResponse(
        as_of_date=_dataset.as_of_date,
        inactivity_days=settings.inactivity_days,
        stagnation_sessions=settings.stagnation_sessions,
        commitment_threshold=settings.commitment_threshold,
        gas_min=settings.gas_min,
        gas_max=settings.gas_max,
        ai_enabled=runtime_state.ai_enabled,
        ai_key_configured=bool((settings.openrouter_api_key or "").strip()),
        openrouter_model=settings.openrouter_model,
        openrouter_base_url=settings.openrouter_base_url,
        ai_max_iterations=settings.ai_max_iterations,
        gas_formula_summary=GAS_FORMULA_SUMMARY,
        baseline_handling_rule=BASELINE_HANDLING_RULE,
        active_status_rule=ACTIVE_STATUS_RULE,
        escalation_alert_text_note=(
            "Wellbeing escalation banner is strictly restricted to the Coach role API payload."
        ),
    )


@app.get("/api/directory", response_model=list[CoacheeDirectoryItem])
def get_directory() -> list[CoacheeDirectoryItem]:
    return build_directory(_dataset)


# --- Role-Scoped Endpoints (Backend RBAC Projection) -------------------------


@app.get("/api/roles/coachee/{coachee_id}", response_model=CoacheeRoleResponse)
def get_coachee_role_view(coachee_id: str) -> CoacheeRoleResponse:
    result = project_coachee_view(_dataset, coachee_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Coachee '{coachee_id}' not found.")
    return result


@app.get("/api/roles/sponsor/{coachee_id}", response_model=SponsorRoleResponse)
def get_sponsor_role_view(coachee_id: str) -> SponsorRoleResponse:
    result = project_sponsor_view(_dataset, coachee_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Coachee '{coachee_id}' not found.")
    return result


@app.get("/api/roles/coach", response_model=CoachRoleResponse)
def get_coach_role_view(coach_id: Optional[str] = Query(default=None)) -> CoachRoleResponse:
    return project_coach_view(_dataset, coach_id)


@app.get("/api/roles/partner", response_model=PartnerRoleResponse)
def get_partner_role_view() -> PartnerRoleResponse:
    return project_partner_view(_dataset)


# --- Data Quality & Issues Log -----------------------------------------------


@app.get("/api/data-quality", response_model=DataQualityResponse)
def get_data_quality() -> DataQualityResponse:
    return DataQualityResponse(
        as_of_date=_dataset.as_of_date,
        raw_counts=_dataset.raw_counts,
        summary=_dataset.summary,
        issues=_dataset.issues,
    )


# --- AI Control, LangGraph Drafting & Human Approval -------------------------


@app.get("/api/ai/status", response_model=AiStatusResponse)
def get_ai_status() -> AiStatusResponse:
    return _ai_status_payload()


@app.post("/api/ai/kill-switch", response_model=AiStatusResponse)
def toggle_ai_kill_switch(body: AiKillSwitchRequest) -> AiStatusResponse:
    runtime_state.set_ai_enabled(body.enabled)
    return _ai_status_payload()


@app.get("/api/ai/drafts", response_model=list[AiDraftRecord])
def list_ai_drafts(coachee_id: Optional[str] = Query(default=None)) -> list[AiDraftRecord]:
    return _draft_store.list_drafts(coachee_id=coachee_id)


@app.post("/api/ai/draft-gas-levels", response_model=AiWorkflowResult)
def draft_gas_levels(body: GenerateGasDraftRequest):
    is_escalated = False
    if body.coachee_id:
        metrics = compute_coachee_metrics(_dataset)
        cm = metrics.get(body.coachee_id)
        if cm is not None and cm.escalation_flag:
            is_escalated = True

    result = run_gas_levels_workflow(
        goal_statement=body.goal_statement,
        competency=body.competency,
        role_context=body.role_context,
        coachee_id=body.coachee_id,
        private_note_input=body.private_note,
        is_coachee_escalated=is_escalated,
        draft_store=_draft_store,
    )
    if result.status == DraftStatus.BLOCKED:
        return JSONResponse(status_code=403, content=result.model_dump(mode="json"))
    if result.status == DraftStatus.DISABLED:
        return JSONResponse(status_code=503, content=result.model_dump(mode="json"))
    return result


@app.post("/api/ai/draft-prep-brief", response_model=AiWorkflowResult)
def draft_prep_brief(body: GeneratePrepBriefRequest):
    metrics = compute_coachee_metrics(_dataset)
    cm = metrics.get(body.coachee_id)
    if cm is None:
        raise HTTPException(status_code=404, detail=f"Coachee '{body.coachee_id}' not found.")

    caseloads = {c.coach_id: c for c in compute_coach_caseloads(_dataset, metrics)}
    flags = compute_coachee_flags(_dataset, cm, caseloads)
    # Strip escalation flag label from facts passed into the AI module
    non_sensitive_flags = [f for f in flags if f.flag_type.value != "escalation_flag_set"]
    brief = build_presession_brief_facts(_dataset, cm, non_sensitive_flags)

    safe_facts = {
        "coachee_id": brief.coachee_id,
        "current_gas_display": brief.current_gas_display,
        "days_since_last_session": brief.days_since_last_session,
        "commitment_ratio_display": brief.commitment_ratio_display,
        "stalled_goals": brief.stalled_goals,
        "active_flag_labels": brief.active_flag_labels,
        "recent_sponsor_checkin": brief.recent_sponsor_checkin,
    }

    result = run_prep_brief_workflow(
        coachee_id=body.coachee_id,
        brief_facts_safe=safe_facts,
        private_note_input=body.private_note,
        is_coachee_escalated=cm.escalation_flag,
        draft_store=_draft_store,
    )
    if result.status == DraftStatus.BLOCKED:
        return JSONResponse(status_code=403, content=result.model_dump(mode="json"))
    if result.status == DraftStatus.DISABLED:
        return JSONResponse(status_code=503, content=result.model_dump(mode="json"))
    return result


@app.post("/api/ai/drafts/{draft_id}/approve", response_model=AiDraftRecord)
def approve_ai_draft(draft_id: str, body: ApproveDraftRequest) -> AiDraftRecord:
    approved = _draft_store.approve_draft(
        draft_id=draft_id,
        approved_by=body.approved_by,
        gas_levels=body.gas_levels,
        prep_brief=body.prep_brief,
    )
    if approved is None:
        raise HTTPException(status_code=404, detail=f"Draft '{draft_id}' not found.")
    return approved


# --- Compiled React Frontend Static Hosting + SPA Fallback -------------------

_dist_dir: Path = settings.frontend_dist_dir
if (_dist_dir / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(_dist_dir / "assets")), name="assets")


@app.get("/{full_path:path}")
def serve_spa(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API endpoint not found.")
    if _dist_dir.is_dir():
        candidate = (_dist_dir / full_path).resolve()
        if full_path and candidate.is_file() and str(candidate).startswith(str(_dist_dir.resolve())):
            return FileResponse(str(candidate))
        index_file = _dist_dir / "index.html"
        if index_file.is_file():
            return FileResponse(str(index_file))
    return JSONResponse(
        status_code=200,
        content={
            "message": "Frontend bundle not built yet. Run: npm --prefix frontend run build",
            "api_docs": "/docs",
        },
    )
