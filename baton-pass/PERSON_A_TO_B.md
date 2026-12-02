# Handoff: Person A → Person B (AI & Extraction)

- **Sending Role:** Person A (Data Generation & Testing)
- **Receiving Role:** Person B (AI & Reading — `extraction/`)
- **Status:** Ready for Person B intake (Person A deliverables verified 7/7 tests passing)

---

## 1. Read First

1. [AGENTS.md](../AGENTS.md)
2. [extraction/AGENTS.md](../extraction/AGENTS.md)
3. [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md) (especially §1, §3, §11)
4. [.agents/skills/invoice-pdf-ocr/SKILL.md](../.agents/skills/invoice-pdf-ocr/SKILL.md)
5. [baton-pass/SHARED_HANDOFF.md](SHARED_HANDOFF.md)

---

## 2. Relevant Existing Files (Ready to Use)

| Artifact | Path | Description |
|---|---|---|
| 40 Synthetic Invoice PDFs | `data/invoices/invoice_0001.pdf` … `invoice_0040.pdf` | 36 digital ReportLab PDFs across 3 layouts + 4 scanned PDFs |
| 4 Scanned PDFs (OCR Test Set) | `data/invoices/invoice_0024.pdf` … `invoice_0027.pdf` | 150 DPI image-based PDFs with slight rotation (`±1.1°–1.8°`), light blur, and noise (`< 50` embedded text chars) |
| Master Ground Truth | [data/ground_truth.json](../data/ground_truth.json) | Keyed by filename; holds `invoice_id`, `scenario`, `layout`, `is_scanned`, `expected_decision`, `expected_codes`, and `expected_extraction` |
| Derived Per-Invoice Truth | `data/truth/invoice_0001.json` … `invoice_0040.json` | Derived directly from `expected_extraction` in `data/ground_truth.json` |
| Extraction Cache Directory | `data/cache/` | Gitignored directory reserved for Person B's `<sha256>.json` cached extractions |

---

## 3. Canonical Extraction Payload Contract (`docs/DATA_CONTRACTS.md` §3)

Person B's `extract_invoice(path)` output must match the schema stored in `data/truth/*.json`:

- Top-level keys: `invoice_id`, `file_name`, `vendor_name`, `vendor_gstin`, `invoice_number`, `invoice_date`, `due_date`, `po_number`, `line_items`, `subtotal`, `tax_amount`, `total`, `bank_account_last4`, `currency`, `field_confidence`, `grounding`, `evidence`, `extraction_warnings`.
- `line_items` elements: `description`, `quantity`, `unit_price`, `tax_rate`, `line_total`.
- **Formatting rules:**
  - Monetary fields (`unit_price`, `tax_rate`, `line_total`, `subtotal`, `tax_amount`, `total`) are **two-decimal strings** without commas or currency symbols (e.g., `"16000.00"`).
  - Dates use `YYYY-MM-DD`.
  - Currency is `"INR"`.
  - Missing fields must be `null` (`None` in Python)—never fabricate missing values or calculate missing totals.
- **Confidence, grounding, evidence, and warnings:**
  - `field_confidence`: float `0.0`–`1.0` for `invoice_number`, `vendor_gstin`, `po_number`, `total` (do not assign `1.0` when unavailable).
  - `grounding`: boolean map indicating whether each key field is supported by source text.
  - `evidence`: short source text snippets or page references supporting extracted fields.
  - `extraction_warnings`: list of strings (e.g., `"PO number is not printed on the invoice."` on `invoice_0035.pdf`).

---

## 4. What Must Not Be Changed Without Team Agreement

- Do not alter `data/invoices/*.pdf`, `data/ground_truth.json`, `data/truth/*.json`, or `generator/`.
- Do not rename or change field types in `docs/DATA_CONTRACTS.md` without coordinating with Persons A and C.
- **Core boundary:** AI extraction must never make financial decisions (`AUTO_APPROVE`, `FLAG`, `REJECT`), overwrite vendor bank details, or alter extracted totals to hide `invoice_0039.pdf`'s `MATHS_ERROR`.

---

## 5. Pending Items & Warnings

- **OCR Verification Pending:** `invoice_0024.pdf`–`invoice_0027.pdf` have `< 50` embedded text characters and were visually verified as legible, but **Tesseract OCR accuracy has not yet been tested** (Tesseract binary and Person B's `extraction/` module are not yet set up/implemented).
- **Missing PO Case (`invoice_0035.pdf`):** `po_number` is intentionally omitted (`null`). Ensure `extraction/` returns `po_number: null` with a warning rather than guessing a PO number.
- **Invalid GSTIN (`invoice_0038.pdf`) & Math Error (`invoice_0039.pdf`):** Extract the literal printed 13-char GSTIN (`"27ABCDE1234F1"`) and literal printed total (`"11170.00"`) verbatim—do not "correct" them.

---

## 6. Concrete First Task for Person B

1. Confirm local Tesseract OCR installation and configure `.env` from `.env.example` (never commit `.env`).
2. Implement `extraction/reader.py` (`read_pdf_text`, 200 DPI PyMuPDF+Tesseract OCR fallback when `< 50` non-whitespace chars), `extraction/llm.py`, and `extraction/prompts.py` returning the `docs/DATA_CONTRACTS.md` §3 payload with SHA-256 caching under `data/cache/<sha256>.json`.
3. Test extraction first on `invoice_0001.pdf` (Layout 1), `invoice_0002.pdf` (Layout 2), `invoice_0003.pdf` (Layout 3, two-line PO), and `invoice_0024.pdf` (scanned), comparing extracted fields against `data/truth/invoice_XXXX.json`.
