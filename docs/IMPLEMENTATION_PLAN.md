# Implementation Plan — Accounts Payable AI Employee

> Grounded in `docs/reference/AP_Build_Plan_B1.pdf` (§4, §8, §9) and `docs/reference/AP_Roles_Detailed.pdf` (Part 2).
> **Current Status:** Phase 0 (Audit & Planning) in progress. Application coding begins only after contract & open-question sign-off.

---

## 1. Prioritized Feature Scope

- **Must-Have (Build First):** Invoice intake (`POST /invoices/upload`), PDF/OCR extraction (`extraction/`), vendor & GSTIN check, duplicate check, 3-way match (`2%` tolerance), deterministic decision engine, plain-words reasons, Review Queue UI, Audit log, Dashboard.
- **Should-Have (Core 4-Day Plan):** Approval routing slabs, payment scheduling (including 45-day MSME rule assumption), vendor email drafts, approver reminders, arithmetic check (`MATHS_ERROR`), extraction confidence (`LOW_CONFIDENCE`).
- **Bonus / Stretch (Only After Day 3 Core Freeze):** `n8n` email trigger (included in Day 3 role plan), `BANK_CHANGED` fraud alert (included in Day 2 rules list), Hindi email translation, Crustdata/Olostep online vendor lookup, outgoing billing pre-send check.

---

## 2. Parallel Work & Stand-Ins

Nobody blocks on another teammate after Hour 1 contract freeze:

| Task | Real Dependency | Day-1 Stand-In |
|---|---|---|
| B (`reader.py`, `llm.py`) | A's PDFs | Any sample PDF or A's 3-PDF sample pack |
| C (`db.py`, `rules.py`, `main.py`) | A's CSVs & B's `extract_invoice()` | Hand-typed dicts matching `docs/DATA_CONTRACTS.md` + stub `extract_invoice()` |
| D (`ui/` screens) | C's FastAPI endpoints | `ui/mock_api.py` (`USE_MOCK=True`) |
| D (`n8n/workflow.json`) | C's `/upload` & `/process` | Setup n8n account, test Gmail, and IMAP trigger first |
| A (`tests/`, `ground_truth.json`) | C's backend | Write `ground_truth.json` and rule unit tests from contracts immediately |

**Critical Path:** `A's first 10 invoices -> B's extract_invoice() v1 -> C's process_invoice() -> D's UI screens`.

---

## 3. 4-Day Execution Plan & Integration Checkpoints

### Pre-Phase / Environment Readiness (Before Day 1 Coding)
- Install Python 3.11+ and Tesseract OCR on all developer machines.
- Approve and populate `requirements.txt` and resolve open contract questions.
- Create role branches: `a-data`, `b-ai`, `c-backend`, `d-ui` from `main`.

### Day 1 — Walking Skeleton
- **Person A:** Deliver **H1** Sample pack (3 PDFs + 3–5 row CSVs) within 2 hours; build `vendors.csv` (10 official), ~40 POs, receipts; deliver **H2** first 10 clean invoices + `data/truth/*.json` by end of Day 1 morning/evening.
- **Person B:** Build `llm.py` (Gemini/Groq, temp=0, timeout) and `reader.py` (PyMuPDF + 200 DPI Tesseract); test extraction prompt on sample pack and 10 invoices; deliver **H3** rough `extract_invoice()` to C.
- **Person C:** Build `db.py`, `load_data.py`, FastAPI skeleton (`/health`, `/invoices/upload`), and first 3 rules (`VENDOR_UNKNOWN`, `DUPLICATE_EXACT`, `PO_MISSING`).
- **Person D:** Build `mock_api.py`, 4-page Streamlit layout (starting with Review Queue), and set up n8n + dedicated test Gmail.
- **Checkpoint 1 (End of Day 1):** One clean invoice flows end-to-end: `PDF -> B -> C -> D`.

### Day 2 — Full Rules, 40 Invoices & Real API Connection
- **Person A:** Generate all 40 invoices (3 layouts, planted mistakes, 2 boundary cases) + `ground_truth.json` + 4 scanned PDFs (`make_scans.py`, **H5**). Run first E2E accuracy test (**H6**).
- **Person B:** Add Pydantic validation + 1 retry, grounding check (`confidence`), SHA-256 cache (`data/cache/`), run on all 40 invoices vs `data/truth/*.json`, generate field accuracy table.
- **Person C:** Implement all remaining 7 rules + `decide()` + `process_invoice()` + basic `audit_log`; notify D (**H4**).
- **Person D:** Connect Upload page to real API (`USE_MOCK=False`) and implement "Process all demo invoices" bulk action with progress bar.
- **Checkpoint 2 (End of Day 2):** All 40 invoices process end-to-end; accuracy table generated; Review Queue displays real flagged cases.

### Day 3 — Explanations, Routing, Payments, Dashboard & Core Freeze
- **Person A:** Complete `tests/test_rules.py` (pass/fail/edge cases) and `tests/test_end_to_end.py`; configure Keploy API recording & team star/verify; file bug list to B & C.
- **Person B:** Implement `summaries.py` (`summarize_case`, `draft_vendor_email`, `draft_approver_reminder`) with numeric grounding safety check and deterministic template fallbacks (**H7**).
- **Person C:** Implement `routing.py`, `payments.py`, complete `audit.py`, `/review`, `/stats`, `/audit/{id}`, and integrate B's summaries/emails in `try/except`; resolve A's bug list.
- **Person D:** Complete Review Queue actions, Dashboard (metrics, money protected, exceptions bar chart, editable hours-saved assumptions), Audit Trail page, and `n8n/workflow.json`.
- **Checkpoint 3 (End of Day 3 — CORE FREEZE):** All Must-Have and Should-Have features working; no new features after Day 3.

### Day 4 — Hardening, Deployment & Demo Rehearsal
- **Person A:** Build `generator/reset_demo.py`, run 3 reproducible full-suite passes, export accuracy chart for slides.
- **Person B:** Polish tone, rate-limit retries, verify all 40 demo invoices are cached in `data/cache/`.
- **Person C:** Performance optimization (40 invoices in ~1–2 min), cold-start DB seeding on FastAPI startup, deploy backend to Render with D.
- **Person D:** Deploy Streamlit to Community Cloud, verify hosted E2E flow + local backup, record 2-minute backup video, build 6 presentation slides, lead 3 timed rehearsals.
- **Checkpoints 4 & 5 (Day 4 Midday & End):** Hosted app live, backup video recorded, 3 rehearsals complete.
