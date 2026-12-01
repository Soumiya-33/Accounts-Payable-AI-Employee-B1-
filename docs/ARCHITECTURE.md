# System Architecture — Accounts Payable AI Employee

> Grounded in `docs/reference/AP_Build_Plan_B1.pdf` and `docs/reference/AP_Roles_Detailed.pdf`.

---

## 1. High-Level Architecture

The system enforces strict separation between **document intelligence (AI)**, **financial rules & persistence (Python backend)**, **human review & visualization (Streamlit)**, and **event intake (n8n)**.

```text
+-------------------+       +------------------------+       +-----------------------+
|   n8n Workflow    |       |     Streamlit UI       |       |   Synthetic Data &    |
| (IMAP Trigger ->  |       | (Upload, Review Queue, |       |   Test Suite (A)      |
|  HTTP -> Notify)  |       |  Dashboard, Audit)     |       | generator/, tests/    |
+---------+---------+       +-----------+------------+       +-----------+-----------+
          |                             |                                |
          | REST (JSON / Multipart)     | REST (JSON / Multipart)        | CSV Seed + Pytest
          v                             v                                v
+------------------------------------------------------------------------------------+
|                              FastAPI Backend (backend/)                            |
|  main.py -> rules.py -> decision.py -> routing.py -> payments.py -> audit.py       |
+-------------------+--------------------------------------------+-------------------+
                    | Python call                                | SQL (sqlite3)
                    v                                            v
+---------------------------------------+       +------------------------------------+
|   AI Extraction & Comms (extraction/) |       |        SQLite Database             |
|   reader.py -> llm.py -> prompts.py   |       |  vendors, purchase_orders,         |
|   summaries.py + data/cache/<sha256>  |       |  receipts, invoices, decisions,    |
+---------------------------------------+       |  reviews, audit_log                |
                                                +------------------------------------+
```

---

## 2. Module Boundaries & Responsibilities

| Module | Owner | Inputs | Outputs | Strict Boundary |
|---|---|---|---|---|
| `generator/` | Person A | Seed `42`, synthetic config | `data/vendors.csv`, `purchase_orders.csv`, `receipts.csv`, `data/invoices/*.pdf`, `data/truth/*.json`, `data/ground_truth.json` | No backend business logic; never uses LLM to generate ground truth |
| `extraction/` | Person B | PDF path (`extract_invoice`), invoice + decision JSON (`summarize_case`, `draft_vendor_email`, `draft_approver_reminder`) | Validated invoice dict (with `confidence`), 2–3 sentence summary, vendor email draft, reminder | Never approves, flags, or rejects; never calculates or invents invoice numbers |
| `backend/` | Person C | Uploaded PDF, CSV master data, extracted JSON | Validation `RuleResult`s, `AUTO_APPROVE`/`FLAG`/`REJECT`, approver, `pay_by`, SQLite records, REST API | Sole authority for financial decisions; never delegates rules to LLM, UI, or n8n |
| `ui/` | Person D | REST responses from `API_URL` (or `mock_api.py` when `USE_MOCK=True`) | 4 Streamlit pages (Upload, Review Queue, Dashboard, Audit Trail) | Never computes decisions or edits SQLite directly |
| `n8n/` | Person D | Dedicated test Gmail IMAP email with PDF attachment | Calls `POST /invoices/upload` & `POST /invoices/{id}/process`; notifies on `FLAG` | Thin glue only; zero matching/validation logic |
| `tests/` | A & C | Rule inputs, synthetic PDFs, `ground_truth.json`, FastAPI app | `pytest` pass/fail + accuracy table; Keploy recorded API tests | Never alters `ground_truth.json` to make failing code pass |

---

## 3. Data & Control Flow

### 3.1 Invoice Processing Flow
1. **Intake:** `POST /invoices/upload` receives a PDF, assigns `invoice_id` (e.g., `INV-0001`), stores file path/metadata in `invoices`, and appends `uploaded` to `audit_log` (`actor="system"`).
2. **Extraction:** `POST /invoices/{id}/process` calls `extraction.reader.extract_invoice(path)`:
   - Computes SHA-256 of PDF; returns `data/cache/<sha256>.json` if present.
   - Extracts text via PyMuPDF (`fitz`); if `< 50` non-whitespace chars, renders pages at ~200 DPI and runs `pytesseract.image_to_string()`.
   - Calls Gemini or Groq (`temperature=0`, timeout + retry), strips code fences, validates JSON with Pydantic (1 retry with validation error on failure).
   - Grounds `invoice_number`, `vendor_gstin`, `po_number`, `total` against raw text (normalized spaces/commas) to assign `confidence` scores (`1.0` or `0.0`).
   - Saves cache and returns structured invoice dict. Backend logs `extracted` (`actor="ai"`).
3. **Deterministic Validation:** `backend/rules.py` runs all 10 rules using `Decimal` arithmetic and SQLite lookups against `vendors`, `purchase_orders`, `receipts`, and prior `invoices`. Logs `rule_checked`.
4. **Decision, Routing & Scheduling:**
   - `backend/decision.py` evaluates failed rules: any `reject` severity → `REJECT` (`status="REJECTED"`); else any `flag` severity → `FLAG` (`status="NEEDS_REVIEW"`); else `AUTO_APPROVE` (`status="PAID_SCHEDULED"`).
   - `backend/routing.py` assigns `approver` by total slab (`null` if `REJECT`).
   - `backend/payments.py` computes `pay_by` and `recommended_pay_date` (`null` if not `AUTO_APPROVE`, or computed schedule on approval).
   - Persists to `decisions` and logs `decided` / `routed` / `payment_scheduled` (`actor="system"`).
5. **AI Explanations (Non-blocking):** If `FLAG` or `REJECT`, backend calls `summarize_case()` and `draft_vendor_email()` wrapped in `try/except` with deterministic template fallbacks, saving `summary_text` and `email_draft` on `invoices`.
6. **Human Review:** On `NEEDS_REVIEW`, reviewer submits `POST /invoices/{id}/review` (`APPROVE` or `REJECT`). Backend inserts into `reviews`, updates `invoices.status` (preserving original `decisions` row), and logs `reviewed` (`actor="human:<reviewer>"`).

---

## 4. Technology Stack

| Layer | Technology | Purpose & Notes |
|---|---|---|
| Language | Python 3.11+ | Primary runtime across all modules |
| Backend API | FastAPI + Uvicorn + Pydantic | REST endpoints, auto-generated `/docs`, strict schema validation |
| Persistence | SQLite (`sqlite3`) | Zero-setup single-file DB at `DATABASE_PATH` (`data/ap_employee.db`) |
| Fuzzy Matching | `rapidfuzz` | Tolerate minor vendor name formatting variance before/alongside GSTIN matching |
| PDF & OCR | PyMuPDF (`fitz`), Pillow, `pytesseract` + Tesseract binary | Embedded text extraction + 200 DPI raster OCR for scans |
| LLM Providers | `google-genai` (Gemini) / `groq` (Groq) | Configurable via `LLM_PROVIDER`; free-tier friendly with SHA-256 cache |
| Data Gen | Faker (`en_IN`), ReportLab, `pandas` | Deterministic synthetic CSVs, 3 PDF layouts, 150 DPI rotated/noisy scans |
| Frontend | Streamlit, `requests`, `pandas` | 4-page web app with `USE_MOCK` switch |
| Automation | n8n (Cloud/Self-hosted) | IMAP email trigger + HTTP orchestration |
| Testing | `pytest`, `httpx`, Keploy | Unit, boundary, ground-truth E2E, and recorded API tests |
| Hosting | Render (FastAPI), Streamlit Community Cloud (UI) | Free-tier deployment; startup hook auto-seeds DB if empty |

> **Audit Note on Dependencies:** `requirements.txt` is currently empty (`0` bytes) and must be populated with team approval (including `python-multipart` for file uploads and `httpx` for FastAPI `TestClient`). Python and Tesseract are not currently detected on PATH in this environment.

---

## 5. Deployment & Resilience Architecture

- **Cold-Start DB Seeding:** Free Render instances reset ephemeral disks on restart. `backend/main.py` startup event checks whether `vendors` is empty and runs `load_data.py` automatically to load `data/vendors.csv`, `data/purchase_orders.csv`, and `data/receipts.csv`.
- **LLM Quota Protection:** All 40 demo PDFs are pre-cached under `data/cache/<sha256>.json` (note: `data/cache/` is in `.gitignore`—for hosted demo resilience, either warm the cache on startup or decide whether to commit demo cache fixtures).
- **Local Fallback:** Full stack runs locally (`uvicorn backend.main:app` + `streamlit run ui/app.py`) as Plan B during live judging.
