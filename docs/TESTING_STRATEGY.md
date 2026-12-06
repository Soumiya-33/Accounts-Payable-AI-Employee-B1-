# Testing & Demonstration Strategy — Accounts Payable AI Employee

> Grounded in `docs/reference/AP_Roles_Detailed.pdf`, `docs/reference/AP_Build_Plan_B1.pdf`, and `.agents/skills/python-testing/`.

---

## 1. Testing Principles

1. **Test Behaviour, Not Private Internals:** Test public rule functions, extraction contracts, and FastAPI endpoints against expected outputs.
2. **Deterministic & Offline Unit Tests:** Unit tests must never depend on live Gemini/Groq API calls; mock external LLM/network boundaries.
3. **Decimal Precision & Boundary Coverage:** Explicitly test exact boundary values (`2.00%`, `2.01%`, `2.50%`, exact currency-rounded math reconciliation with no arbitrary ₹1.00 tolerance, approval slab boundaries `50,000.00` / `50,000.01` / `2,00,000.00` / `2,00,000.01`).
4. **Never Alter Ground Truth to Pass Failing Code:** Discrepancies between actual and expected outcomes must be diagnosed and fixed in `extraction/` or `backend/`.
5. **Evidence Before Claims:** Report exact test counts, skipped tests, and failures from actual runs.

---

## 2. Test Suite Structure (`tests/`)

| File | Owner | Focus |
|---|---|---|
| `tests/conftest.py` | A & C | Shared isolated fixtures: temp SQLite DB (`DATABASE_PATH`), isolated `UPLOAD_DIR`, synthetic master data, FastAPI `TestClient` |
| `tests/test_data_generation.py` | A | Seed `42` reproducibility, 10 official vs 2 unknown vendors, GSTIN shape, 40 PDFs, 4 scans, ground-truth consistency |
| `tests/test_invoice_extraction.py` | B & A | Schema validation, malformed GSTIN / missing PO / printed total preservation |
| `tests/test_extract_invoice.py` | B & A | PyMuPDF digital text, Tesseract OCR fallback (`< 50` chars), JSON fence stripping, grounding confidence, SHA-256 cache hit/invalidation, LLM timeout/fallback |
| `tests/test_summaries.py` | B | AI summary/email/reminder generation, numeric hallucination fallback, and caching |
| `tests/test_evaluate.py` | B | Extraction accuracy comparison helpers and rate-limit handling |
| `tests/test_processor_and_repeat_process.py` | C & A | Summary persistence on `/process`, fallback behavior, and idempotent repeat `/process` |
| `tests/test_rules_fixes.py` | C & A | `QTY_OVER_RECEIVED` Decimal precision, optional `BANK_CHANGED` last-4, normalized duplicate checks, `2.00%`/`2.01%`/`2.50%` variance & `50,000`/`2,00,000` approval boundaries |
| `tests/test_rules.py` | A & C | `VENDOR_UNKNOWN`, `GSTIN_FORMAT`, `PO_MISSING`, `MATHS_ERROR`, `LOW_CONFIDENCE`, `decide()` precedence, and `payments.py` schedule logic |
| `tests/test_api.py` | C & A | `/health`, `/invoices/upload` (valid + 400/413/415), `/invoices/{id}/process` (409/503), `/invoices`, `/invoices/{id}`, `/invoices/{id}/review` (201/409/422), `/stats`, `/audit/{id}`, `/invoices/{id}/send-email` |
| `tests/test_end_to_end.py` | A | Uploads & processes all 40 demo PDFs through FastAPI against `data/ground_truth.json` in an isolated DB (`28/11/1`), plus explicit failure reporting in `backend/eval_ground_truth.py` |

---

## 3. Key Scenarios & Boundary Matrix

- **Price Tolerance (`PRICE_MISMATCH`):** `0%` (pass), `2.0%` exact (pass), `2.01%` (flag), `2.5%` (flag), `10%–25%` (flag), negative/lower price (pass), zero PO reference price (explicit safe handling).
- **Arithmetic (`MATHS_ERROR`):** Exact currency-rounded match (pass), any currency-rounded line/subtotal/tax/total mismatch (flag), missing totals (`null`).
- **Duplicates:** Exact same vendor + normalized invoice number (`REJECT`), same vendor + total + date + different invoice number (`FLAG`), re-processing the same `invoice_id` (must NOT self-match!).
- **Vendor & GSTIN:** Valid registered vendor (pass), unknown vendor not in `vendors.csv` (`VENDOR_UNKNOWN`), invalid 13-char/malformed GSTIN (`GSTIN_FORMAT`), changed `bank_account_last4` (`BANK_CHANGED`).
- **PO & Receipts:** Missing PO (`null`), nonexistent PO, PO belonging to another vendor (`PO_MISSING`), billed qty > received qty (`QTY_OVER_RECEIVED`), missing receipt.
- **Extraction & Fallback:** Corrupted/empty PDF, rotated/blurred scan, missing `GEMINI_API_KEY`/`GROQ_API_KEY`, rate-limit 429, malformed LLM JSON, numeric hallucination caught in summary/email fallback.
- **Human Review:** `NEEDS_REVIEW` -> `APPROVE` -> `PAID_SCHEDULED`; `NEEDS_REVIEW` -> `REJECT` -> `REJECTED`; original automated `decisions` row preserved; `audit_log` records `human:<reviewer>`.

---

## 4. Ground-Truth Comparison & Accuracy Reporting

1. **Field-Level Extraction Accuracy (Person B):** Compare `extract_invoice()` output across all 40 PDFs against `data/truth/*.json` per field (`vendor_name`, `vendor_gstin`, `invoice_number`, `invoice_date`, `due_date`, `po_number`, `subtotal`, `tax_amount`, `total`) and report clean vs. scanned accuracy separately.
2. **Decision Accuracy (Person A & C):** Compare backend `/process` output (`decision`, `reasons[].code`) against `data/ground_truth.json` across all 40 invoices, reporting:
   - Total tested, correct decisions, incorrect decisions, accuracy `%`, and per-file mismatch diagnostics (e.g., `inv_017.pdf: expected FLAG [PRICE_MISMATCH], got AUTO_APPROVE`).

---

## 5. Keploy API Testing Strategy

- Owned and coordinated by **Person A** (with all 4 teammates completing the required Keploy repository star/verification step for the hackathon badge).
- Run FastAPI locally with a clean seeded SQLite DB (`python generator/reset_demo.py`), record representative API calls (`/health`, `/invoices/upload`, `/invoices/{id}/process`, `/invoices/{id}`, `/invoices/{id}/review`, `/stats`, `/audit/{id}`), and replay in Keploy test mode as a regression layer.
- Keploy stays strictly a black-box API test harness; it must contain zero business logic.

---

## 6. Demo Dataset Distribution (40 Invoices — Resolved)

The team has locked the canonical demo distribution (`AGENTS.md` §6, `README.md` §2, `docs/DATA_CONTRACTS.md` §11):
- **28 `AUTO_APPROVE`** (27 zero-variance clean invoices including 4 scanned PDFs + 1 at exact `2.00%` price tolerance PASS)
- **11 `FLAG`** (`3` Price mismatch including `2.50%` boundary + `1` Duplicate possible + `2` Unknown vendor + `1` Missing PO + `2` Excess invoiced quantity + `1` Invalid GSTIN format + `1` Mathematical error > ₹10.00)
- **1 `REJECT`** (`1` Exact duplicate)
- **Total:** 40 invoices (`28 + 11 + 1 = 40`).
