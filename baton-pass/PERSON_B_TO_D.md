# Handoff: Person B → Person D (Frontend, Automation & Demo)

- **Sending Role:** Person B (AI & Reading — `extraction/`)
- **Receiving Role:** Person D (Screens, Automation & Demo — `ui/`, `n8n/`)
- **Last Updated:** 2026-12-04
- **Commit:** `e81ec55`
- **Branch:** `b-extraction`
- **Status:** Complete (`extraction/` implemented; 92/92 offline pytest passing). Note: Streamlit UI consumes Person C's FastAPI endpoints, not `extraction/` directly.

---

## 1. Read First

1. [AGENTS.md](../AGENTS.md)
2. [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md)
3. [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md) (§3 Extraction Payload, §6 Decision Response)
4. [baton-pass/PERSON_B_TO_C.md](PERSON_B_TO_C.md)

---

## 2. `extraction/summaries.py` Functions & Return Formats

Once Person C wires [extraction/summaries.py](../extraction/summaries.py) into the backend, these three outputs power the Review Queue explanations, vendor email drafts, and approver reminders:

1. **`summarize_case(invoice: dict, decision: dict) -> str`**
   - Returns **2 to 3 plain-English sentences** for a finance reviewer summarizing the vendor, invoice, amount, decision, and failed rules (from `rule_results`).
   - Works for `AUTO_APPROVE`, `FLAG`, and `REJECT`.

2. **`draft_vendor_email(invoice: dict, decision: dict) -> str`**
   - **Exact return format:** `"Subject: ...\n\n<body>"` (the first line starts with `"Subject: "`, followed by one blank line, then the email body).
   - For `FLAG` / `REJECT`: politely states the discrepancy using exact numbers from the facts, asks for a corrected invoice or credit note when relevant, and **never promises payment**.
   - For `AUTO_APPROVE`: returns a short neutral `"No Action Required"` note stating no vendor action is needed.
   - *(Note for `/send-email` UI alignment: `POST /invoices/{invoice_id}/send-email` in [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md) §10 returns separate `subject` and `body` fields, so `email_draft` can be split on the first `\n\n` if displayed in separate subject/body inputs.)*

3. **`draft_approver_reminder(invoice: dict, decision: dict | None = None) -> str`**
   - Returns **2 to 3 short lines** naming the invoice (`invoice_number` or `invoice_id`), vendor, amount, and flagged rules/decision.

**Safety guarantees:** None of the three functions ever raise exceptions or leak API keys/stack traces; if the LLM is unavailable or invents any unsupported number or date, they automatically return deterministic Python templates covering all 10 canonical rule codes.

---

## 3. Nullable Fields & Extraction Metadata for UI Display

Person D should handle `null` values cleanly in UI tables and detail cards (never assume every extracted field is a non-empty string):

- **`po_number`:** May be `null` (for example, `invoice_0035.pdf` intentionally omits it, returning `"po_number": null`).
- **Other nullable header fields:** `vendor_name`, `vendor_gstin`, `invoice_number`, `invoice_date`, `due_date`, `subtotal`, `tax_amount`, `total`, and `bank_account_last4` can all be `null` on unreadable/failed PDFs.
- **`line_items`:** Array of objects (`[]` if none found or extraction failed); each line's `description`, `quantity`, `unit_price`, `tax_rate`, and `line_total` may also be `null` if unreadable.
- **`field_confidence`:** Float (`0.0` or `1.0`) covering only the 4 key fields (`invoice_number`, `vendor_gstin`, `po_number`, `total`). Do not assume other fields have confidence scores.
- **`grounding`:** Strict booleans (`true` / `false`) for the same 4 key fields indicating whether the extracted text appears in the PDF/OCR source text (`true` does **not** prove the value is mathematically or legally valid).
- **`evidence`:** Dictionary for the 4 key fields whose values are short trimmed source text snippets (~120 chars max) **or `null`** (e.g., `evidence["po_number"]` is `null` on `invoice_0035.pdf`).
- **`extraction_warnings`:** List of strings (`[]` when clean):
  - Missing PO: `"PO number is not printed on the invoice."`
  - Unverified field: `"<Field> could not be verified in the source text."`
  - Complete extraction failure: first warning starts with `"Extraction failed:"`.

---

## 4. Demo `data/cache/` Pre-Warming Note

- Person B caches PDF extractions (`data/cache/<sha256>.json`) and AI-written summaries (`data/cache/summary_<sha256>.json`) inside `data/cache/`.
- **`data/cache/` is listed in `.gitignore` and is NOT committed to git.**
- **Demo impact:**
  - Locally, running the 40-invoice dataset pre-warms `data/cache/` so repeated demo runs are fast and consume zero LLM quota.
  - In a fresh hosted deployment (such as Render cold start), `data/cache/` starts empty—processing uncached PDFs will make live Gemini API calls (subject to free-tier rate limits; `evaluate.py` spaces calls by 6s) and requires both `GEMINI_API_KEY` (or `GROQ_API_KEY`) and the `tesseract` binary installed in the backend container unless cache files are pre-seeded/warmed on startup.

---

## 5. Dataset Accuracy Note for Demo Rehearsals

- **Digital invoices:** `36/36` exact across all header fields and line items (`41/41` line items).
- **Scanned invoices (`0024`–`0027`):** `invoice_0025.pdf` and `invoice_0027.pdf` scan noise (OCR GSTIN misreads) has been flagged to Person A.
