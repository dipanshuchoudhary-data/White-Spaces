# White Spaces — Tool A: 1:1 Coaching Pathway Tracker

![Python 3.11](https://img.shields.io/badge/Python-3.11-0F172A?style=flat-square)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend_RBAC-047857?style=flat-square)
![LangGraph](https://img.shields.io/badge/LangGraph-Iterative_Workflow-B45309?style=flat-square)
![React + TypeScript](https://img.shields.io/badge/React_18-Vite_+_Tailwind-0F172A?style=flat-square)
![Reference Date](https://img.shields.io/badge/As_Of-2026--12--10-475569?style=flat-square)

Executive-ready **1:1 Coaching Pathway Tracker** built for White Spaces BFSI middle-management coaching cohorts across the UAE and Saudi Arabia. Tracks Goal Attainment Scaling (GAS) progress on a `-2` to `+2` scale with **100% CSV-traceable numbers**, **backend-enforced role privacy**, **deterministic automated flags**, and a **single bounded iterative LangGraph AI module** with human sign-off.

---

## Quickstart

No paid API key is required to launch or inspect the full application. With AI OFF or `OPENROUTER_API_KEY` empty, every chart, metric, flag, role view, and data quality check works 100%.

**macOS / Linux (bash/zsh):**

```bash
uv sync
npm --prefix frontend install && npm --prefix frontend run build
uv run uvicorn backend.main:app --port 8000
```

**Windows (PowerShell 5.1):**

```powershell
uv sync
npm --prefix frontend install; npm --prefix frontend run build
uv run uvicorn backend.main:app --port 8000
```

Open **http://127.0.0.1:8000** in your browser. Interactive OpenAPI docs are available at **http://127.0.0.1:8000/docs**.

### Optional OpenRouter AI Setup

1. Copy `.env.example` to `.env`.
2. Paste your key into `OPENROUTER_API_KEY=...`.
3. Optionally swap `OPENROUTER_MODEL` (default: `openai/gpt-4o-mini`) or set `AI_ENABLED=false` without editing any application code (ready for future UAE/KSA regional model hosting).

---

## System Architecture

```mermaid
flowchart LR
    UI["React + Vite + TS UI\n(4 Roles, RTL, Drawers)"] -->|REST /api/*| API["FastAPI Thin API\n(Role Pydantic response_model)"]
    API --> RBAC["RBAC Projection Service\n(backend/engine/rbac.py)"]
    RBAC --> METRICS["Pure-Python Metrics & Flags\n(metrics.py / flags.py)"]
    METRICS --> DATA["CSV Ingestion & Validator\n(backend/data/ingestion.py)"]
    DATA -->|read-only| CSV["Raw CSVs (read-only)\ntoolA_coaching/*.csv"]
    API --> AI["Single AI Module\n(backend/ai/workflow.py)"]
    AI -->|HTTPS JSON| OR["OpenRouter API\n(Configurable Model)"]
    API --> STORE["Local Draft Store\n(draft_store.json)"]
```

- **Read-only source data:** `toolA_coaching/*.csv` files are never modified.
- **Single source of truth for metrics:** All GAS scores, splits, percentages, and flags are computed in Python and returned with row-level provenance (`Trace to CSV`).
- **Isolated AI layer:** `backend/ai/workflow.py` is the only module importing `langchain` or `langgraph` (enforced by `pytest`).

---

## Data Validation Pipeline

```mermaid
flowchart TD
    RAW["4 Raw CSV Files\n(321 data rows total)"] --> SCHEMA["Schema, Type & Format Checks\n(dates, integers, Y/N, whitespace)"]
    SCHEMA --> DOMAIN["Domain Rule Checks\n(GAS in [-2,2], kept<=made, <=AS_OF_DATE, window)"]
    DOMAIN --> XREF["Cross-File Referential Checks & Dedup\n(coach_id, coachee_id, goal_id)"]
    XREF --> CLEAN["Validated In-Memory Store\n(314 valid rows: 4 coaches, 21 coachees,\n49 goals, 240 sessions)"]
    XREF --> LOG["Immutable Data Issues Log\n(12 entries: 7 Blocked, 3 Flagged, 2 Corrected)"]
```

See [DATA_ISSUES_LOG.md](./DATA_ISSUES_LOG.md) for every single row caught, raw value, disposition, and downstream metric impact.

---

## LangGraph Iterative AI Workflow

Both AI features (**5-Level GAS Rubric Drafter** and **3-Bullet Pre-Session Prep Framing**) share one real cyclic `StateGraph` inside `backend/ai/workflow.py`:

```mermaid
flowchart TD
    S["START"] --> G["1. guardrail_check\n(escalation + private note check)"]
    G -->|"Escalated or private note"| B["END (status=blocked, HTTP 403)"]
    G -->|"Safe"| A["2. availability_check\n(AI_ENABLED + API key)"]
    A -->|"Off or missing key"| D["END (status=disabled, HTTP 503)"]
    A -->|"Approved"| N3["3. sanitize_context\n(iterative entry + feedback)"]
    N3 --> N4["4. generate_draft\n(OpenRouter ChatOpenAI)"]
    N4 --> N5["5. validate_draft\n(fenced-JSON parse + Pydantic + safety)"]
    N5 -->|"Invalid & iteration < max (3)"| N3
    N5 -->|"Invalid & max reached"| E["END (status=error)"]
    N5 -->|"Valid"| ST["6. stamp_draft\n(status=Draft, model, UTC time)"]
    ST --> Z["END (awaiting human Approve)"]
```

- **Bounded iterative loop on Node 3:** When Node 2 (`availability_check`) approves, Nodes `3 -> 4 -> 5` loop back to **Node 3 (`sanitize_context`)** up to `AI_MAX_ITERATIONS=3` times whenever JSON parsing, schema validation, distinctness, length, or safety checks fail — feeding exact validation errors into the next pass while recording every attempt in `iteration_history`.
- **Human Sign-Off:** Outputs always start as `"Draft"` with `approved_by=None`. Inline editing and approval persist `approved_by` and UTC `approved_at` in `backend/data/draft_store.json`.

---

## What Was Built

| Capability                               | Details                                                                                                                                                    |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **4-Role Backend RBAC Switcher**   | Separate Pydantic v2 response schemas for `coachee`, `coach`, `sponsor`, and `partner` (`extra="forbid"`).                                       |
| **Interactive GAS Pathway Ladder** | Visual `-2` to `+2` ladder with animated Baseline/Latest markers paired with Recharts session trends.                                                  |
| **Trace to CSV Inspector**         | Slide-over drawer on every key score, percentage, split, and flag showing formula, numerator/denominator, source files, included IDs, and excluded issues. |
| **Coach Caseload & 5 Flags**       | Evaluates inactivity (>28d), stagnation (last 3 identical per goal), commitments (<50%, `N/A` if 0 made), escalation, and coach caseload cap.            |
| **60-Second Pre-Session Brief**    | Deterministic Python facts card with optional AI 3-bullet framing (hard-blocked when escalation is active).                                                |
| **Sponsor Privacy Shield**         | Confirms private coach notes and wellbeing alerts are stripped at the FastAPI layer (`0 private fields leaked`).                                         |
| **Partner BFSI Splits**            | Mean GAS, `n`, and % at `0+` split by Finance vs. Non-Finance and Nationalisation Track (Emiratisation / Saudisation / None).                          |
| **Global AI Kill Switch & RTL**    | Header toggle switches AI OFF/ON live at runtime; LTR/RTL toggle flips `document.documentElement.dir` with Tailwind logical properties.                  |
| **Data Quality & Issues View**     | Summary strip + searchable/filterable table of all 12 logged anomalies across all 4 CSVs.                                                                  |

---

## Exact Formula & Flag Definitions (`AS_OF_DATE = 2026-12-10`)

- **Coachee GAS Score:** Equal-weighted mean of each eligible goal's latest valid chronological post-baseline session rating (same-date ties pick the highest `session_id`). Goals with zero valid post-baseline sessions are **excluded** from the mean and labeled explicitly (baseline is never substituted).
- **Share at 0 or Above:** `count(exact unrounded GAS >= 0) / eligible_coachees * 100`. Displayed rounded to 2 decimals (`GAS`) and 1 decimal (`%`). Zero division guarded (`N/A`).
- **Active Coachee Rule:** `engagement_start <= AS_OF_DATE <= engagement_end`.
- **Headline Sample Numbers:** `21` valid coachees · `49` valid goals · `240` valid sessions · Mean GAS **`1.17`** (`1.1667` exact) · Share at `>= 0`: **`21 / 21 (100.0%)`**.

| # | Flag                            | Exact Rule (Centralized in `backend/config.py`)                                        | Triggered in Sample                                                |
| - | ------------------------------- | ---------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| 1 | No session in 28 days           | `(AS_OF_DATE - latest_valid_session_date).days > 28` (or 0 valid sessions after start) | `CE05` (40d), `CE12` (40d)                                     |
| 2 | No rating change (3 sessions)   | Per goal: `>= 3` valid sessions and last 3 ratings identical                           | `G017` (`CE08`, `[0,0,0]`), `G018` (`CE08`, `[0,0,0]`) |
| 3 | Fewer than 50% commitments kept | `SUM(kept) / SUM(made) < 0.50` (`N/A`, no flag if `made == 0`)                     | `CE14` (`5/35 = 14.3%`)                                        |
| 4 | Escalation flag set             | Any valid session with normalized `escalation_flag == 'Y'`                             | `CE02` (`S0014`, `yes→Y`), `CE17` (`S0190`, `Y`)      |
| 5 | Coach above max caseload        | `active_coachees > max_active_coachees`                                                | `C04` Coach Omar (`6 / 4`, 2 over cap)                         |

---

## Privacy & ICF AI Ethics Controls

- **Coachee, Sponsor, and Partner** JSON responses physically omit `private_note`, `session_notes`, `escalation_flag`, `escalation_alert`, and wellbeing strings (verified by `tests/test_rbac.py`).
- **Only the Coach role** receives `"Refer under the wellbeing protocol"` when an escalation is active (`CE02` and `CE17`).
- **Hard AI Isolation:** `guardrail_check` runs *before* `availability_check` and *before* any LLM call, returning HTTP `403` whenever a coachee has an active escalation flag or request text contains private/wellbeing markers.

---

## Out of Scope

Intentionally excluded: AI coaching chat, video calls, booking/scheduling, payments, login/authentication, and live HRIS integrations. Known trade-offs for this local version: JSON file draft store (swap for Postgres in multi-user production), in-memory CSV load on startup, and small-sample caution on nationalisation sub-cohorts (`n=4` Saudisation, `n=6` Emiratisation).

---

## Docs & Verification

- [PARTNER_MEMO.md](./PARTNER_MEMO.md) — 1-page partner briefing
- [DATA_ISSUES_LOG.md](./DATA_ISSUES_LOG.md) — audit log of all 12 CSV issues
- [AI_LOG_TEMPLATE.md](./AI_LOG_TEMPLATE.md) — AI usage, verification log & transcript
- Automated tests: `uv run pytest -v` (`19/19` passing, zero paid network calls required)
