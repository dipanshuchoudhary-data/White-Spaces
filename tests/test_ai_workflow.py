"""Tests for centralized LangGraph workflow, iterative node 3 loop, kill switch & guardrails."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.ai.workflow import run_gas_levels_workflow, run_prep_brief_workflow
from backend.config import runtime_state
from backend.data.draft_store import DraftStore
from backend.main import app
from backend.models.ai import DraftStatus, GasLevelsPayload

client = TestClient(app)


def _valid_gas_json() -> str:
    return json.dumps(
        {
            "level_minus2": "Worse than today: monthly 1:1 reviews are cancelled regularly.",
            "level_minus1": "No change: monthly 1:1 reviews happen irregularly with ad-hoc agendas.",
            "level_0": "Expected: monthly 1:1 reviews held with every direct report on schedule.",
            "level_plus1": "Better than expected: structured 1:1s consistently include career feedback.",
            "level_plus2": "Best plausible: holds exemplary 1:1s and mentors peer managers on cadence.",
            "rationale": "Anchored to observable monthly meeting cadence and peer coaching.",
        }
    )


def test_only_single_ai_module_imports_langchain_or_langgraph():
    backend_root = Path("backend")
    offenders: list[str] = []
    for py_file in backend_root.rglob("*.py"):
        content = py_file.read_text(encoding="utf-8")
        if "langchain" in content or "langgraph" in content:
            normalized = py_file.as_posix()
            if normalized != "backend/ai/workflow.py":
                offenders.append(normalized)
    assert offenders == [], f"LangChain/LangGraph leaked outside workflow.py: {offenders}"


def test_guardrail_hard_blocks_escalated_coachee_and_private_notes_before_llm():
    llm_called = False

    def spy_llm(sys_p: str, usr_p: str) -> str:
        nonlocal llm_called
        llm_called = True
        return _valid_gas_json()

    # Escalated coachee hard-blocked
    res_esc = run_gas_levels_workflow(
        goal_statement="Improve stakeholder communication across treasury teams",
        coachee_id="CE17",
        is_coachee_escalated=True,
        llm_invoker=spy_llm,
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
    )
    assert res_esc.status == DraftStatus.BLOCKED
    assert llm_called is False
    assert res_esc.node_trace == ["guardrail_check"]

    # Private note content injected in request hard-blocked
    res_note = run_gas_levels_workflow(
        goal_statement="Support coachee after private coach note mentioned burnout",
        is_coachee_escalated=False,
        private_note_input="Private coach note (placeholder): wellbeing concern raised",
        llm_invoker=spy_llm,
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
    )
    assert res_note.status == DraftStatus.BLOCKED
    assert llm_called is False
    assert res_note.node_trace == ["guardrail_check"]


def test_kill_switch_and_missing_key_disable_cleanly_while_core_api_works():
    try:
        # API kill switch OFF
        toggle = client.post("/api/ai/kill-switch", json={"enabled": False})
        assert toggle.status_code == 200
        assert toggle.json()["ai_enabled"] is False

        ai_res = client.post(
            "/api/ai/draft-gas-levels",
            json={"goal_statement": "Improve delegation across branch reconciliation"},
        )
        assert ai_res.status_code == 503
        assert ai_res.json()["status"] == "disabled"

        # Non-AI endpoints remain 200 OK
        assert client.get("/api/roles/partner").status_code == 200
        assert client.get("/api/roles/coach?coach_id=C01").status_code == 200
        assert client.get("/api/data-quality").status_code == 200

        # Escalated coachee CE17 still returns 403 BLOCKED even when AI is OFF (guardrail runs first!)
        esc_res = client.post(
            "/api/ai/draft-prep-brief",
            json={"coachee_id": "CE17"},
        )
        assert esc_res.status_code == 403
        assert esc_res.json()["status"] == "blocked"
    finally:
        runtime_state.reset_ai_override()

    # Missing key graceful disable in workflow
    no_key_res = run_gas_levels_workflow(
        goal_statement="Improve credit paper acceptance rates first time",
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "",
    )
    assert no_key_res.status == DraftStatus.DISABLED
    assert no_key_res.node_trace == ["guardrail_check", "availability_check"]


def test_iterative_node_3_refinement_loop_recovers_from_bad_first_pass():
    calls = 0
    seen_user_prompts: list[str] = []

    def flaky_llm(sys_p: str, usr_p: str) -> str:
        nonlocal calls
        calls += 1
        seen_user_prompts.append(usr_p)
        if calls == 1:
            # First pass fails validation (duplicate terse levels + missing JSON shape)
            return json.dumps(
                {
                    "level_minus2": "Same description here for testing",
                    "level_minus1": "Same description here for testing",
                    "level_0": "Too short",
                    "level_plus1": "Better than expected performance consistently",
                    "level_plus2": "Best plausible performance and mentors peers",
                }
            )
        # Second pass wraps valid JSON in markdown code fences -> fallback parser handles it!
        return f"Here is the corrected draft:\n```json\n{_valid_gas_json()}\n```"

    res = run_gas_levels_workflow(
        goal_statement="Hold monthly 1:1 reviews with every direct report",
        competency="Developing others",
        llm_invoker=flaky_llm,
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
        max_iterations=3,
    )
    assert res.status == DraftStatus.DRAFT
    assert calls == 2
    assert res.iterations_used == 2
    assert res.node_trace == [
        "guardrail_check",
        "availability_check",
        "sanitize_context",
        "generate_draft",
        "validate_draft",
        "sanitize_context",  # looped back to node 3!
        "generate_draft",
        "validate_draft",
        "stamp_draft",
    ]
    assert "REVISION REQUIRED (attempt 2/3)" in seen_user_prompts[1]
    assert res.iteration_history[0].passed_validation is False
    assert res.iteration_history[1].passed_validation is True
    assert res.draft is not None
    assert res.draft.status == "Draft"
    assert res.draft.approved_by is None


def test_iterative_loop_stops_at_max_iterations_when_always_invalid():
    calls = 0

    def broken_llm(sys_p: str, usr_p: str) -> str:
        nonlocal calls
        calls += 1
        return "not json at all, sorry!"

    res = run_gas_levels_workflow(
        goal_statement="Improve delegation so reconciliations close cleanly",
        llm_invoker=broken_llm,
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
        max_iterations=3,
    )
    assert res.status == DraftStatus.ERROR
    assert calls == 3
    assert res.iterations_used == 3
    assert len(res.iteration_history) == 3
    assert res.draft is None


def test_draft_and_human_approval_persistence(tmp_path: Path):
    store = DraftStore(path=tmp_path / "drafts.json")
    res = run_prep_brief_workflow(
        coachee_id="CE01",
        brief_facts_safe={
            "coachee_id": "CE01",
            "current_gas_display": "1.50",
            "days_since_last_session": 10,
            "commitment_ratio_display": "30/35 (85.7%)",
            "stalled_goals": [],
            "active_flag_labels": [],
            "recent_sponsor_checkin": "On track (checked in within 28d)",
        },
        draft_store=store,
        llm_invoker=lambda s, u: json.dumps(
            {
                "bullets": [
                    "Acknowledge strong momentum at 1.50 GAS across both active goals.",
                    "Confirm commitment habit holding steady at 30/35 (85.7%).",
                    "Explore how to sustain progress ahead of the next sponsor check-in.",
                ],
                "opening_question": "Which recent win felt most transferable to your team?",
            }
        ),
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
    )
    assert res.draft is not None
    assert res.draft.status == "Draft"
    assert res.draft.approved_by is None

    approved = store.approve_draft(
        res.draft.draft_id,
        approved_by="Coach Amal (C01)",
    )
    assert approved is not None
    assert approved.status == "Approved"
    assert approved.approved_by == "Coach Amal (C01)"
    assert approved.approved_at is not None

    # Reload from disk to confirm persistence
    reloaded = DraftStore(path=tmp_path / "drafts.json").get_draft(res.draft.draft_id)
    assert reloaded is not None
    assert reloaded.status == "Approved"
    assert reloaded.approved_by == "Coach Amal (C01)"

    # Also test edited GAS level approval marks edited_by_human=True
    gas_res = run_gas_levels_workflow(
        goal_statement="Improve credit memo quality for faster committee approval",
        draft_store=store,
        llm_invoker=lambda s, u: _valid_gas_json(),
        ai_enabled_getter=lambda: True,
        api_key_getter=lambda: "sk-test-fake",
    )
    assert gas_res.draft is not None
    edited_payload = GasLevelsPayload.model_validate(gas_res.draft.gas_levels.model_dump())
    edited_payload.level_0 = "Expected: Credit memos pass committee review on first submission >= 80%."
    gas_approved = store.approve_draft(
        gas_res.draft.draft_id,
        approved_by="Coach Ravi (C02)",
        gas_levels=edited_payload,
    )
    assert gas_approved is not None
    assert gas_approved.edited_by_human is True
