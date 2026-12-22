"""LangGraph + OpenRouter workflow for GAS drafting and pre-session coaching briefs.

All LangChain/LangGraph imports and LLM calls are isolated to this module.

Graph flow:
  START
    -> guardrail_check         (node 1: blocks escalated coachees & private notes)
         |-- blocked   -> END
         |-- safe      -> availability_check  (node 2: kill switch & API key check)
                            |-- disabled -> END
                            |-- approved -> sanitize_context   (node 3: iterative entry)
                                              -> generate_draft (node 4: OpenRouter call)
                                              -> validate_draft (node 5: JSON parse + Pydantic checks)
                                                   |-- retry (invalid & iteration < max_iterations)
                                                   |     -> sanitize_context (node 3, with error feedback)
                                                   |-- valid -> stamp_draft -> END
                                                   |-- max_retries_exceeded -> END (status=error)
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from backend.config import runtime_state, settings
from backend.data.draft_store import DraftStore
from backend.models.ai import (
    AiDraftRecord,
    AiTaskType,
    AiWorkflowResult,
    DraftStatus,
    GasLevelsPayload,
    IterationAttemptRecord,
    PrepBriefPayload,
)

# Private / wellbeing content markers hard-blocked BEFORE any LLM invocation
_PRIVATE_MARKERS = (
    "private coach note",
    "wellbeing concern",
    "wellbeing protocol",
    "refer under the wellbeing",
    "escalation_flag",
    "private_note",
    "suicid",
    "self-harm",
    "burnout crisis",
    "medical leave",
    "confidential hr note",
)

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

LlmInvoker = Callable[[str, str], str]


class DraftGraphState(TypedDict, total=False):
    """Typed state flowing through every LangGraph node and iterative loop edge."""

    task_type: str
    coachee_id: Optional[str]
    goal_statement: Optional[str]
    competency: Optional[str]
    role_context: Optional[str]
    private_note_input: Optional[str]
    is_coachee_escalated: bool
    brief_facts_safe: Optional[dict[str, Any]]

    # Iterative loop state (nodes 3 -> 4 -> 5 -> loop back to 3)
    iteration: int
    max_iterations: int
    validation_errors: list[str]
    iteration_history: list[dict[str, Any]]
    node_trace: list[str]

    # Prompt / raw response / parsed payload
    system_prompt: str
    user_prompt: str
    raw_llm_output: str
    parsed_payload: Optional[dict[str, Any]]

    # Outcome / status
    status: str
    message: str
    guardrail_reason: Optional[str]
    draft: Optional[dict[str, Any]]
    llm_error: Optional[str]


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    """Defensive JSON extraction handling markdown fences & preamble/postamble prose."""
    text = (raw_text or "").strip()
    if not text:
        raise ValueError("LLM returned an empty response.")

    # 1. Try raw JSON directly
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    except json.JSONDecodeError:
        pass

    # 2. Try fenced code block ```json ... ```
    fence_match = _JSON_FENCE_RE.search(text)
    if fence_match:
        candidate = fence_match.group(1).strip()
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    # 3. Try outermost {...} slice
    start_idx = text.find("{")
    end_idx = text.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        candidate = text[start_idx : end_idx + 1]
        parsed = json.loads(candidate)
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("Could not extract a valid JSON object from model output.")


def _contains_private_marker(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    low = text.lower()
    for marker in _PRIVATE_MARKERS:
        if marker in low:
            return marker
    return None


def _default_openrouter_invoker(system_prompt: str, user_prompt: str) -> str:
    """Invoke OpenRouter via langchain-openai ChatOpenAI using centralized config."""
    llm = ChatOpenAI(
        api_key=settings.openrouter_api_key,
        base_url=settings.openrouter_base_url,
        model=settings.openrouter_model,
        temperature=0.2,
        timeout=settings.ai_request_timeout_seconds,
        max_retries=1,
    )
    response = llm.invoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=user_prompt),
        ]
    )
    content = response.content
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(
            part.get("text", "") if isinstance(part, dict) else str(part)
            for part in content
        )
    return str(content)


def build_draft_workflow(
    *,
    llm_invoker: Optional[LlmInvoker] = None,
    ai_enabled_getter: Optional[Callable[[], bool]] = None,
    api_key_getter: Optional[Callable[[], Optional[str]]] = None,
    model_name_getter: Optional[Callable[[], str]] = None,
    max_iterations_default: Optional[int] = None,
):
    """Compile the real LangGraph StateGraph with injectable LLM callable for zero-network tests."""
    invoker = llm_invoker or _default_openrouter_invoker
    get_enabled = ai_enabled_getter or (lambda: runtime_state.ai_enabled)
    get_key = api_key_getter or (lambda: settings.openrouter_api_key)
    get_model = model_name_getter or (lambda: settings.openrouter_model)
    default_max_iter = (
        max_iterations_default
        if max_iterations_default is not None
        else settings.ai_max_iterations
    )

    def guardrail_check(state: DraftGraphState) -> DraftGraphState:
        trace = list(state.get("node_trace") or [])
        trace.append("guardrail_check")

        # 1. Hard-block escalated coachees (checked against authoritative backend dataset!)
        if state.get("is_coachee_escalated"):
            reason = (
                "Hard safety block: this coachee has an active wellbeing escalation flag. "
                "No escalated record or note may enter an LLM prompt (ICF AI ethics guardrail)."
            )
            return {
                "node_trace": trace,
                "status": DraftStatus.BLOCKED.value,
                "guardrail_reason": reason,
                "message": reason,
            }

        # 2. Hard-block any private note or sensitive marker in request inputs
        for field_val in (
            state.get("private_note_input"),
            state.get("goal_statement"),
            state.get("role_context"),
            state.get("competency"),
        ):
            marker = _contains_private_marker(field_val)
            if marker is not None:
                reason = (
                    "Hard safety block: private coach note or wellbeing content detected "
                    f"(matched '{marker}'). Content was rejected before touching any LLM."
                )
                return {
                    "node_trace": trace,
                    "status": DraftStatus.BLOCKED.value,
                    "guardrail_reason": reason,
                    "message": reason,
                }

        return {
            "node_trace": trace,
            "guardrail_reason": None,
        }

    def availability_check(state: DraftGraphState) -> DraftGraphState:
        trace = list(state.get("node_trace") or [])
        trace.append("availability_check")

        if not get_enabled():
            return {
                "node_trace": trace,
                "status": DraftStatus.DISABLED.value,
                "message": (
                    "AI generation is currently turned OFF via the global AI kill switch. "
                    "All dashboards, GAS math, flags, and data checks continue to work normally."
                ),
            }

        api_key = (get_key() or "").strip()
        if not api_key:
            return {
                "node_trace": trace,
                "status": DraftStatus.DISABLED.value,
                "message": (
                    "OPENROUTER_API_KEY is not configured in .env. "
                    "AI drafting is gracefully disabled while all core features remain fully active."
                ),
            }

        return {
            "node_trace": trace,
            "iteration": 0,
            "max_iterations": state.get("max_iterations") or default_max_iter,
            "validation_errors": [],
            "iteration_history": [],
        }

    def sanitize_context(state: DraftGraphState) -> DraftGraphState:
        """Node 3 (Iterative loop entry): sanitizes approved context and applies prior-pass feedback."""
        trace = list(state.get("node_trace") or [])
        trace.append("sanitize_context")

        iteration = int(state.get("iteration", 0)) + 1
        prior_errors = list(state.get("validation_errors") or [])
        task_type = state["task_type"]

        feedback_block = ""
        if iteration > 1 and prior_errors:
            formatted_errs = "\n".join(f"- {err}" for err in prior_errors)
            feedback_block = (
                f"\n\nREVISION REQUIRED (attempt {iteration}/{state.get('max_iterations', default_max_iter)}). "
                "Your previous output failed validation for these exact reasons — fix ALL of them:\n"
                f"{formatted_errs}\n"
                "Return ONLY the corrected raw JSON object."
            )

        if task_type == AiTaskType.GAS_LEVELS.value:
            system_prompt = (
                "You are an executive coaching curriculum assistant supporting BFSI middle managers "
                "in the UAE and Saudi Arabia. Draft concrete, observable, behaviorally anchored "
                "Goal Attainment Scaling (GAS) descriptors across all 5 levels (-2 to +2). "
                "Never include private notes, clinical/wellbeing advice, or markdown prose. "
                "Respond strictly with a single valid JSON object matching these exact keys:\n"
                '{"level_minus2": "...", "level_minus1": "...", "level_0": "...", '
                '"level_plus1": "...", "level_plus2": "...", "rationale": "..."}'
            )
            goal = (state.get("goal_statement") or "").strip()
            comp = (state.get("competency") or "General leadership").strip()
            role_ctx = (state.get("role_context") or "BFSI middle manager").strip()
            user_prompt = (
                f"Goal statement: {goal}\n"
                f"Competency: {comp}\n"
                f"Role context: {role_ctx}\n\n"
                "Requirements:\n"
                "- Each of the 5 levels must be distinct, measurable, and >= 20 characters.\n"
                "- level_0 must describe the expected realistic outcome.\n"
                "- level_minus2 is clearly worse than today; level_plus2 is best plausible outcome."
                f"{feedback_block}"
            )
        else:
            # PREP_BRIEF: strictly pre-computed non-sensitive Python numbers only
            facts = state.get("brief_facts_safe") or {}
            system_prompt = (
                "You are an executive coaching preparation assistant. Using ONLY the sanitized "
                "quantitative summary provided, draft 3 concise, practical coaching preparation "
                "bullets and 1 optional opening question for the coach. Do not invent facts or "
                "numbers, do not give clinical/wellbeing diagnoses, and never speculate on private "
                "notes. Respond strictly with a single valid JSON object matching these exact keys:\n"
                '{"bullets": ["...", "...", "..."], "opening_question": "..."}'
            )
            safe_facts_json = json.dumps(
                {
                    "coachee_id": facts.get("coachee_id"),
                    "current_gas": facts.get("current_gas_display"),
                    "days_since_last_session": facts.get("days_since_last_session"),
                    "commitment_ratio": facts.get("commitment_ratio_display"),
                    "stalled_goals": facts.get("stalled_goals", []),
                    "active_non_sensitive_flags": facts.get("active_flag_labels", []),
                    "sponsor_checkin_status": facts.get("recent_sponsor_checkin"),
                },
                indent=2,
            )
            user_prompt = (
                "Sanitized pre-session facts (computed deterministically in Python):\n"
                f"{safe_facts_json}\n\n"
                "Requirements:\n"
                "- Return exactly 3 non-empty, action-oriented bullets grounded in the numbers above.\n"
                "- Keep tone calm, factual, and ICF-aligned."
                f"{feedback_block}"
            )

        return {
            "node_trace": trace,
            "iteration": iteration,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "llm_error": None,
        }

    def generate_draft(state: DraftGraphState) -> DraftGraphState:
        """Node 4: the ONLY node that invokes the external LLM (OpenRouter)."""
        trace = list(state.get("node_trace") or [])
        trace.append("generate_draft")

        try:
            raw_text = invoker(state["system_prompt"], state["user_prompt"])
            return {
                "node_trace": trace,
                "raw_llm_output": raw_text,
                "llm_error": None,
            }
        except Exception as exc:
            err_name = type(exc).__name__
            return {
                "node_trace": trace,
                "raw_llm_output": "",
                "llm_error": f"Model request failed ({err_name}): {str(exc)[:180]}",
            }

    def validate_draft(state: DraftGraphState) -> DraftGraphState:
        """Node 5: defensive JSON extraction, Pydantic schema validation & quality gate."""
        trace = list(state.get("node_trace") or [])
        trace.append("validate_draft")

        iteration = int(state.get("iteration", 1))
        max_iter = int(state.get("max_iterations", default_max_iter))
        history = list(state.get("iteration_history") or [])
        errors: list[str] = []
        parsed_data: Optional[dict[str, Any]] = None

        if state.get("llm_error"):
            errors.append(str(state["llm_error"]))
        else:
            raw_text = state.get("raw_llm_output", "")
            # Check output does not echo private/wellbeing markers
            leaked_marker = _contains_private_marker(raw_text)
            if leaked_marker:
                errors.append(
                    f"Output safety violation: generated text referenced restricted marker '{leaked_marker}'."
                )

            try:
                obj = _extract_json_object(raw_text)
                if state["task_type"] == AiTaskType.GAS_LEVELS.value:
                    validated = GasLevelsPayload.model_validate(obj)
                    level_texts = [
                        validated.level_minus2.strip().lower(),
                        validated.level_minus1.strip().lower(),
                        validated.level_0.strip().lower(),
                        validated.level_plus1.strip().lower(),
                        validated.level_plus2.strip().lower(),
                    ]
                    if len(set(level_texts)) < 5:
                        errors.append(
                            "All 5 GAS level descriptors (-2 to +2) must be distinct and non-duplicate."
                        )
                    parsed_data = validated.model_dump()
                else:
                    validated_brief = PrepBriefPayload.model_validate(obj)
                    if any(len(b.strip()) < 10 for b in validated_brief.bullets):
                        errors.append(
                            "Each of the 3 coaching prep bullets must be substantive (>= 10 characters)."
                        )
                    parsed_data = validated_brief.model_dump()
            except (ValueError, json.JSONDecodeError) as parse_err:
                errors.append(f"JSON parsing failed: {parse_err}")
            except ValidationError as schema_err:
                compact = "; ".join(
                    f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}"
                    for e in schema_err.errors()[:4]
                )
                errors.append(f"Schema validation failed: {compact}")

        passed = len(errors) == 0
        history.append(
            IterationAttemptRecord(
                iteration=iteration,
                node_path=["sanitize_context", "generate_draft", "validate_draft"],
                passed_validation=passed,
                validation_errors=errors,
            ).model_dump()
        )

        if not passed and iteration >= max_iter:
            return {
                "node_trace": trace,
                "validation_errors": errors,
                "iteration_history": history,
                "parsed_payload": None,
                "status": DraftStatus.ERROR.value,
                "message": (
                    f"AI draft failed validation after {iteration} iterative attempt(s): "
                    + " | ".join(errors)
                ),
            }

        return {
            "node_trace": trace,
            "validation_errors": errors,
            "iteration_history": history,
            "parsed_payload": parsed_data if passed else None,
        }

    def stamp_draft(state: DraftGraphState) -> DraftGraphState:
        """Node 6: wraps validated payload with accountability metadata (Draft, model, UTC)."""
        trace = list(state.get("node_trace") or [])
        trace.append("stamp_draft")

        task_enum = AiTaskType(state["task_type"])
        payload = state.get("parsed_payload") or {}
        now_utc = datetime.now(timezone.utc)
        draft_id = f"DRF-{uuid.uuid4().hex[:8].upper()}"

        record = AiDraftRecord(
            draft_id=draft_id,
            task_type=task_enum,
            status="Draft",
            ai_generated=True,
            model_name=get_model(),
            generated_at=now_utc,
            approved_by=None,
            approved_at=None,
            coachee_id=state.get("coachee_id"),
            goal_statement=state.get("goal_statement"),
            competency=state.get("competency"),
            gas_levels=GasLevelsPayload.model_validate(payload)
            if task_enum == AiTaskType.GAS_LEVELS
            else None,
            prep_brief=PrepBriefPayload.model_validate(payload)
            if task_enum == AiTaskType.PREP_BRIEF
            else None,
            iterations_used=int(state.get("iteration", 1)),
            max_iterations=int(state.get("max_iterations", default_max_iter)),
            iteration_history=[
                IterationAttemptRecord.model_validate(h)
                for h in state.get("iteration_history", [])
            ],
            edited_by_human=False,
        )

        return {
            "node_trace": trace,
            "status": DraftStatus.DRAFT.value,
            "message": (
                f"Draft generated in {record.iterations_used} pass(es) and awaiting human approval."
            ),
            "draft": record.model_dump(mode="json"),
        }

    def route_after_guardrail(state: DraftGraphState) -> str:
        return "blocked" if state.get("status") == DraftStatus.BLOCKED.value else "safe"

    def route_after_availability(state: DraftGraphState) -> str:
        return "disabled" if state.get("status") == DraftStatus.DISABLED.value else "approved"

    def route_after_validate(state: DraftGraphState) -> str:
        if state.get("status") == DraftStatus.ERROR.value:
            return "failed"
        if state.get("parsed_payload") is not None:
            return "valid"
        # Iterative loop-back to node 3 (`sanitize_context`) when validation fails and retries remain
        return "retry"

    graph = StateGraph(DraftGraphState)
    graph.add_node("guardrail_check", guardrail_check)
    graph.add_node("availability_check", availability_check)
    graph.add_node("sanitize_context", sanitize_context)
    graph.add_node("generate_draft", generate_draft)
    graph.add_node("validate_draft", validate_draft)
    graph.add_node("stamp_draft", stamp_draft)

    graph.add_edge(START, "guardrail_check")
    graph.add_conditional_edges(
        "guardrail_check",
        route_after_guardrail,
        {"blocked": END, "safe": "availability_check"},
    )
    graph.add_conditional_edges(
        "availability_check",
        route_after_availability,
        {"disabled": END, "approved": "sanitize_context"},
    )
    # Iterative refinement cycle (node 3 -> node 4 -> node 5 -> back to node 3 if invalid & retries remain)
    graph.add_edge("sanitize_context", "generate_draft")
    graph.add_edge("generate_draft", "validate_draft")
    graph.add_conditional_edges(
        "validate_draft",
        route_after_validate,
        {"valid": "stamp_draft", "retry": "sanitize_context", "failed": END},
    )
    graph.add_edge("stamp_draft", END)

    return graph.compile()


def _to_workflow_result(final_state: DraftGraphState) -> AiWorkflowResult:
    draft_raw = final_state.get("draft")
    draft_obj = AiDraftRecord.model_validate(draft_raw) if draft_raw else None
    history = [
        IterationAttemptRecord.model_validate(h)
        for h in final_state.get("iteration_history", [])
    ]
    return AiWorkflowResult(
        status=DraftStatus(final_state.get("status", DraftStatus.ERROR.value)),
        message=final_state.get("message", "Completed."),
        draft=draft_obj,
        node_trace=list(final_state.get("node_trace", [])),
        iterations_used=int(final_state.get("iteration", 0)),
        iteration_history=history,
        guardrail_reason=final_state.get("guardrail_reason"),
    )


def run_gas_levels_workflow(
    *,
    goal_statement: str,
    competency: Optional[str] = None,
    role_context: Optional[str] = None,
    coachee_id: Optional[str] = None,
    private_note_input: Optional[str] = None,
    is_coachee_escalated: bool = False,
    draft_store: Optional[DraftStore] = None,
    llm_invoker: Optional[LlmInvoker] = None,
    ai_enabled_getter: Optional[Callable[[], bool]] = None,
    api_key_getter: Optional[Callable[[], Optional[str]]] = None,
    max_iterations: Optional[int] = None,
) -> AiWorkflowResult:
    """Execute the LangGraph GAS 5-level drafter workflow and persist valid Drafts."""
    app = build_draft_workflow(
        llm_invoker=llm_invoker,
        ai_enabled_getter=ai_enabled_getter,
        api_key_getter=api_key_getter,
        max_iterations_default=max_iterations,
    )
    final_state = app.invoke(
        {
            "task_type": AiTaskType.GAS_LEVELS.value,
            "coachee_id": coachee_id,
            "goal_statement": goal_statement,
            "competency": competency,
            "role_context": role_context,
            "private_note_input": private_note_input,
            "is_coachee_escalated": is_coachee_escalated,
            "max_iterations": max_iterations or settings.ai_max_iterations,
        }
    )
    result = _to_workflow_result(final_state)
    if result.draft is not None and draft_store is not None:
        draft_store.save_draft(result.draft)
    return result


def run_prep_brief_workflow(
    *,
    coachee_id: str,
    brief_facts_safe: dict[str, Any],
    private_note_input: Optional[str] = None,
    is_coachee_escalated: bool = False,
    draft_store: Optional[DraftStore] = None,
    llm_invoker: Optional[LlmInvoker] = None,
    ai_enabled_getter: Optional[Callable[[], bool]] = None,
    api_key_getter: Optional[Callable[[], Optional[str]]] = None,
    max_iterations: Optional[int] = None,
) -> AiWorkflowResult:
    """Execute the LangGraph 3-bullet coaching prep brief workflow."""
    app = build_draft_workflow(
        llm_invoker=llm_invoker,
        ai_enabled_getter=ai_enabled_getter,
        api_key_getter=api_key_getter,
        max_iterations_default=max_iterations,
    )
    final_state = app.invoke(
        {
            "task_type": AiTaskType.PREP_BRIEF.value,
            "coachee_id": coachee_id,
            "brief_facts_safe": brief_facts_safe,
            "private_note_input": private_note_input,
            "is_coachee_escalated": is_coachee_escalated,
            "max_iterations": max_iterations or settings.ai_max_iterations,
        }
    )
    result = _to_workflow_result(final_state)
    if result.draft is not None and draft_store is not None:
        draft_store.save_draft(result.draft)
    return result
