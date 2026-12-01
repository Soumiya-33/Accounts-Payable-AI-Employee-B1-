# Handoff: Person A → Person D (Frontend, Automation & Demo)

- **Sending Role:** Person A (Data Generation & Testing)
- **Receiving Role:** Person D (Screens, Automation & Demo — `ui/`, `n8n/`)
- **Status:** Synthetic dataset ready; backend API and extraction service are **not yet implemented** (use `ui/mock_api.py` until Person C exposes FastAPI)

---

## 1. Read First

1. [AGENTS.md](../AGENTS.md)
2. [ui/AGENTS.md](../ui/AGENTS.md)
3. [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md)
4. [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md)
5. [baton-pass/SHARED_HANDOFF.md](SHARED_HANDOFF.md)

---

## 2. Ready Assets for Demo & Mock UI Development

- **40 Synthetic Invoice PDFs:** `data/invoices/invoice_0001.pdf` … `invoice_0040.pdf` (3 distinct ReportLab layouts; `invoice_0024.pdf`–`invoice_0027.pdf` are 150 DPI scanned PDFs).
- **Truth Reference for Mock Payloads:** [data/ground_truth.json](../data/ground_truth.json) and `data/truth/invoice_0001.json` … `invoice_0040.json` reflect the exact `docs/DATA_CONTRACTS.md` §3 extraction fields and expected `28 / 11 / 1` decisions.
- **Expected Demo Distribution (40 Invoices):**
  - `28 AUTO_APPROVE`
  - `11 FLAG` (routed to `NEEDS_REVIEW` for the Review Queue)
  - `1 REJECT` (`invoice_0040.pdf`, `DUPLICATE_EXACT`)
- **Reset Script for Rehearsals:** `.venv\Scripts\python.exe -m generator.reset_demo` cleanly restores `data/` and deletes only the designated `data/ap_employee.db` and SHA-256 extraction cache files.

---

## 3. Contracted Backend Interface & Non-Negotiable UI Boundaries

The backend (`backend/`) is **not yet implemented**; when Person C delivers it, `ui/` must consume only the endpoints documented in [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md):
- `GET /health`
- `POST /invoices/upload`
- `POST /invoices/{invoice_id}/process`
- `GET /invoices` (paginated: `items`, `page`, `page_size`, `total_items`, `total_pages`; supports `?status=...&decision=...`)
- `GET /invoices/{invoice_id}`
- `POST /invoices/{invoice_id}/review` (accepts `reviewer`, `outcome` in `APPROVE | REJECT | REQUEST_CORRECTION`, optional `comment`; allowed only in `NEEDS_REVIEW`)
- `GET /stats` (`total_invoices`, `by_decision`, `by_status`, `total_invoice_value`, `flagged_invoice_value`, `money_protected`)
- `GET /audit/{invoice_id}`
- `POST /invoices/{invoice_id}/send-email` (`email_type`: `APPROVAL_NOTIFICATION | CORRECTION_REQUEST | PAYMENT_SCHEDULED`, simulated only)

**Strict UI & n8n Boundaries:**
- Streamlit must **never** read or write SQLite directly, compute validation/approval decisions, or fabricate dashboard statistics (no hardcoded `28 / 11 / 1` counts; `money_protected` stays `null`/hidden unless backend computes a validated metric).
- Review actions (`APPROVE`, `REJECT`, `REQUEST_CORRECTION`) and simulated vendor email notifications (`POST /invoices/{invoice_id}/send-email`) must always go through FastAPI so `audit_log` stays complete.
- Payment scheduling is simulation only (`PAID_SCHEDULED` does not mean funds were transferred).
- `n8n/workflow.json` must remain a thin IMAP/HTTP trigger wrapper with zero business rules.

---

## 4. What Must Not Be Changed Without Team Agreement

- Do not alter `data/`, `generator/`, or `docs/API_CONTRACTS.md` / `docs/DATA_CONTRACTS.md` shapes without coordinating with Persons A and C.
- Never expose a public unauthenticated demo-reset endpoint in the hosted UI/API (`docs/API_CONTRACTS.md` §11).

---

## 5. Concrete First Task for Person D

1. Build `ui/mock_api.py` matching the exact JSON shapes in [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md) (guarded by `USE_MOCK` in `.env`) using sample payloads modeled on `data/ground_truth.json`.
2. Scaffold `ui/app.py` and `ui/pages/` with the 4 pages (Upload + bulk 40-invoice runner, Review Queue, Dashboard with editable hours-saved assumptions, Audit Trail) so Person D can switch `USE_MOCK=False` as soon as Person C's FastAPI endpoints go live.
