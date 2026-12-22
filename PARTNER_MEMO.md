# Partner Memo — Tool A: 1:1 Coaching Pathway Tracker

**To:** White Spaces Partners  
**From:** AI Builder Team  
**Reference Date:** 10 December 2026 (`AS_OF_DATE = 2026-12-10`) · **Source:** Synthetic sample dataset (`toolA_coaching/`)

> **Bottom Line:** Across **21 valid coachees** (`49` goals, `240` valid sessions), portfolio progress is strong (**mean GAS `1.17`**, **`21/21` (`100.0%`) at `0` or above**), **but data hygiene and operational load need immediate attention.** Automated checks quarantined **7 bad rows**, flagged **3 more**, and normalized **2 format errors** — including a lowercase `yes` escalation flag that a naive parser would have missed. Two coachees have active wellbeing escalations (Coach-only), Coach Omar is **2 coachees over cap (`6/4`)**, and **`CE14` has kept only `14.3%` of commitments**.

---

### What the Tool Does
Tool A turns raw 1:1 coaching CSV logs into a role-aware, audit-grade pathway tracker with zero manual spreadsheet cleanup.
- **Role-based privacy enforced in the backend:** `Coachee`, `Sponsor`, and `Partner` API payloads physically strip private coach notes and wellbeing escalation alerts. Only `Coach` sees `"Refer under the wellbeing protocol"`.
- **Every number is traceable:** Clicking any GAS score, split, percentage, or flag opens the exact formula, numerator/denominator, source CSV IDs, and excluded bad rows.
- **Accountable AI only:** All AI calls live in one LangGraph module behind a live kill switch, hard safety blocks, a 3-pass validation loop, and mandatory human Draft → Approve sign-off.

### What the Sample Data Actually Shows (`n=21` valid coachees)
| Segment | `n` | Mean GAS | Share at `>= 0` | Reading Note |
|---|---:|---:|---:|---|
| **Portfolio Total** | **21** | **1.17** | **21/21 (100.0%)** | Strong headline; watch flat goals & small `n` |
| Finance roles | 11 | 1.32 | 11/11 (100.0%) | Above portfolio average |
| Non-Finance roles | 10 | 1.00 | 10/10 (100.0%) | Solid, 0.32 pts below Finance |
| Non-National (`None` in CSV) | 11 | 1.35 | 11/11 (100.0%) | Largest baseline group |
| Emiratisation (UAE) | 6 | 1.03 | 6/6 (100.0%) | Small sample — monitor trend, avoid overclaiming |
| Saudisation (KSA) | 4 | 0.88 | 4/4 (100.0%) | Smallest group (`n=4`); pulled down by `CE08` (`0.00`) |

### Top 3 Risks to Act On Now
1. **Unresolved coach capacity & orphan assignment:** Coach Omar (`C04`) is overloaded at **`6 / 4` (2 over cap)**, while `CE21` points to a missing coach ID (`C05`). Note: deduplicating duplicate row `CE07` prevented Coach Ravi (`C02`) from appearing falsely maxed out (`6/6` → actual `5/6`).
2. **Stalled momentum & disengagement pockets:** **`CE05` and `CE12`** have gone **40 days** without a valid session (>28-day rule). **`CE08`** has stalled flat at `0` across the last 3 sessions on **both** goals (`G017`, `G018`). **`CE14`** kept only **`5/35` commitments (`14.3%`)**.
3. **Source CSV quality & silent-failure risk:** `7` corrupt rows had to be blocked (`CE07` duplicate, `G050` orphan, out-of-range GAS `3`, blank GAS, `5/3` commitments, future date `2026-12-18` which inflated `CE11` from `0.50` to `1.00`, and pre-engagement session `2026-06-26`). Most critically, `S0014` used lowercase `yes` instead of `Y` — normalizing it protected `CE02`'s wellbeing escalation and AI block.

### Next Steps (Next 5 Business Days)
1. **Coach operations:** Rebalance 2 active coachees off Coach Omar (`C04`) onto `C01`/`C02`/`C03` (`1` slot open each) and confirm who owns **`CE21`** (`C05` missing in roster).
2. **Immediate check-ins:** Coaches follow up on **`CE05`**/**`CE12`** (40-day gap), **`CE14`** (commitment reset), and **`CE08`** (re-anchor stalled goals `G017`/`G018`). Escalation protocols for `CE02` and `CE17` stay strictly within coaching supervision.
3. **Upstream data fix:** Enforce dropdown validation (`Y`/`N`, ISO `YYYY-MM-DD`, GAS `[-2, 2]`, `kept <= made`, non-blank baseline) in the coaching intake form and backfill `G005`'s missing baseline.
4. **Pilot readiness:** Decide whether to deploy with an OpenRouter key (or UAE/KSA regional endpoint) for AI GAS drafting; leave `AI_ENABLED=false` for any client who requests zero-AI delivery.
