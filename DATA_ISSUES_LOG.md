# Data Issues Log — `toolA_coaching/` Raw Sample CSVs

**Reference Date (`AS_OF_DATE`):** `2026-12-10`  
**Source Files Status:** Untouched (read-only ingestion, pure ASCII, no BOM).  
**Validation Engine:** `backend/data/ingestion.py` (tested by `tests/test_ingestion.py`).

## Summary Counts

| File | Raw Data Rows | Valid Rows Used | Blocked Rows | Total Logged Issues |
|---|---:|---:|---:|---:|
| `coaches.csv` | 4 | 4 | 0 | 0 |
| `coachees.csv` | 22 | 21 | 1 | 2 |
| `goals.csv` | 50 | 49 | 1 | 3 |
| `sessions.csv` | 245 | 240 | 5 | 7 |
| **Total** | **321** | **314** | **7** | **12** |

- **Dispositions across 12 logged entries:** **7 `Blocked`** · **3 `Flagged`** · **2 `Corrected with note`** (note: `G050` row 51 has 1 blocking orphan-coachee error + 1 secondary terse-descriptor flag).

---

## Exhaustive Row-Level Issues Table

> Line numbers are 1-based CSV lines (`line 1` = header row; `line 2` = first data row).

| Issue ID | File | Line | Record ID | Field(s) | Raw Value | Normalized | Severity | Issue Description | Disposition | Impact on Metrics |
|---|---|---:|---|---|---|---|---|---|---|---|
| `DQ-001` | `coachees.csv` | 22 | `CE21` | `coach_id` | `C05` | — | High | Orphan coach reference: `C05` does not exist in `coaches.csv` (valid: `C01`–`C04`). | **Flagged** | Coachee retained in portfolio GAS metrics (`n=21`) with unmatched-coach warning; not added to any valid coach caseload and no coach row fabricated. |
| `DQ-002` | `coachees.csv` | 23 | `CE07` | `coachee_id` | `CE07` | — | High | Exact duplicate coachee record (first seen on line 8). | **Blocked** | Deduplicated (line 8 retained). Prevents double-counting in cohort denominator (`22→21`) and Coach `C02` caseload (`6/6→5/6`). |
| `DQ-003` | `goals.csv` | 6 | `G005` | `baseline_rating` | `<blank>` | — | Medium | Missing baseline rating (blank cell). | **Flagged** | Goal retained using valid session ratings (latest `2`); delta from baseline reported as `N/A` (never guessed/imputed). |
| `DQ-004` | `goals.csv` | 51 | `G050` | `coachee_id` | `CE99` | — | High | Orphan coachee reference: `CE99` does not exist in `coachees.csv`. | **Blocked** | Excluded from all goal counts (`50→49`), GAS means, and cohort metrics. |
| `DQ-005` | `goals.csv` | 51 | `G050` | `level_minus2..level_plus2` | `Worse / No change / Expected / Better / Best` | — | Low | Terse/placeholder GAS level descriptors (`<15` chars); not behaviorally anchored. | **Flagged** | Secondary quality note on already-blocked orphan goal `G050`. |
| `DQ-006` | `sessions.csv` | 15 | `S0014` | `escalation_flag` | `yes` | `Y` | High | Non-canonical boolean token (`yes` instead of `Y`/`N`). | **Corrected with note** | Session retained and escalation alert **ACTIVE** for `CE02` (protects wellbeing protocol & AI hard-block). |
| `DQ-007` | `sessions.csv` | 24 | `S0023` | `gas_rating` | `3` | — | High | GAS rating `3` is outside valid scale `[-2, 2]`. | **Blocked** | Excluded from `G005` / `CE03` GAS mean, trend chart, stagnation, and commitment totals. |
| `DQ-008` | `sessions.csv` | 59 | `S0058` | `gas_rating` | `<blank>` | — | High | Missing or non-integer GAS rating (`blank`). | **Blocked** | Excluded from `G012` / `CE06` GAS mean, trend chart, stagnation, and commitment totals. |
| `DQ-009` | `sessions.csv` | 93 | `S0092` | `commitments_kept/made` | `5 kept / 3 made` | — | High | Impossible commitment ratio: `commitments_kept (5) > commitments_made (3)`. | **Blocked** | Excluded from `CE09` commitment hit rate (prevents `>100%` distortion) and session metrics. |
| `DQ-010` | `sessions.csv` | 126 | `S0125` | `session_date` | `2026-12-18` | — | High | Future session date exceeds `AS_OF_DATE` (`2026-12-10`) by 8 days. | **Blocked** | Excluded so `G025` latest valid rating is `1` (`S0124`, `2026-11-03`), keeping `CE11` GAS at **`0.50`** instead of `1.00`. |
| `DQ-011` | `sessions.csv` | 162 | `S0161` | `session_date` | `2026-06-26` | — | High | Session precedes `CE15` `engagement_start` (`2026-07-06`) by 10 days. | **Blocked** | Excluded from `G033` / `CE15` GAS score, trends, commitments, and flags. |
| `DQ-012` | `sessions.csv` | 213 | `S0212` | `session_date` | `22/09/2026` | `2026-09-22` | Low | Non-ISO date format (`DD/MM/YYYY` instead of `YYYY-MM-DD`). | **Corrected with note** | Unambiguously normalized to `2026-09-22`; retained in chronological order for `G043` / `CE19`. |

---

## Valid Escalation Record (NOT a Data Error)
- **`sessions.csv`, line 191 (`S0190`, `CE17` / `G038`, `2026-11-23`):** Canonical `escalation_flag = Y` with placeholder coach note indicating a wellbeing concern. Retained as valid data and surfaces `"Refer under the wellbeing protocol"` **exclusively in the Coach role API** while hard-blocking AI prompts for `CE17`.
