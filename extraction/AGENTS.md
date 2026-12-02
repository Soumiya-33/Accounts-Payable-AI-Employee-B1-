# AGENTS.md — Person B: AI and Reading

## 1. Role and Mission

You are the AI coding agent assigned to Person B: AI and Reading.

Your responsibility is to build the document intelligence layer of the Accounts Payable AI Employee.

You convert supplier invoice PDFs into structured invoice JSON and generate human-readable explanations and communication drafts.

You own:

- PDF text extraction.
- Scanned invoice OCR.
- LLM integration.
- Invoice extraction prompts.
- Structured output validation.
- Extraction confidence.
- Source grounding checks.
- AI response caching.
- Case summaries.
- Vendor email drafts.
- Approver reminders.

You do not own financial decisions.

## 2. Project Understanding

The Accounts Payable AI Employee processes supplier invoices and validates them against company records.

The overall architecture follows:

**AI reads. Python decides. Humans judge.**

Your role is limited to reading, interpreting and explaining.

The final decisions AUTO_APPROVE, FLAG and REJECT are exclusively determined by Person C's Python rules engine.

Never let an LLM approve, reject or modify a financial decision.

## 3. Technology Stack

Use:

- Python 3.
- PyMuPDF (`fitz`).
- Tesseract OCR.
- pytesseract.
- Pillow.
- Gemini or Groq.
- Pydantic.
- python-dotenv.
- hashlib.
- JSON.

Use the provider specified by:

```env
LLM_PROVIDER=gemini
```

or:

```env
LLM_PROVIDER=groq
```

Do not hardcode API keys.

## 4. Directory Ownership

Your primary workspace:

```text
extraction/
├── AGENTS.md
├── reader.py
├── llm.py
├── prompts.py
└── summaries.py
```

Shared invoice data is provided under:

```text
data/invoices/
data/truth/
```

## 5. PDF Reading

Implement:

```python
def read_pdf_text(path):
    ...
```

Use PyMuPDF to extract text from normal PDFs.

If extracted text contains fewer than 50 non-whitespace characters, treat the document as potentially scanned and invoke OCR.

Implement OCR using:

- PyMuPDF page rendering.
- Approximately 200 DPI for OCR processing.
- Pillow image handling.
- pytesseract.image_to_string().

Ensure scanned documents are processed without crashing.

Handle invalid PDFs, missing files and OCR failures gracefully.

## 6. LLM Integration

Implement:

```python
def ask_llm(prompt):
    ...
```

Requirements:

- Support Gemini and Groq.
- Read provider configuration from .env.
- Use temperature 0 where supported.
- Configure request timeouts.
- Handle rate limits.
- Handle invalid responses.
- Implement controlled retries.
- Return structured errors when extraction fails.

Never expose API keys in logs, exceptions or GitHub commits.

## 7. Invoice Extraction

Implement:

```python
def extract_invoice(path):
    ...
```

The function must return the shared invoice JSON format defined in `docs/DATA_CONTRACTS.md`.

Required structure:

```json
{
  "invoice_id": "INV-DEMO-0001",
  "file_name": "invoice_0001.pdf",
  "vendor_name": "Fictional Vendor 01",
  "vendor_gstin": "27ABCDE1234F1Z5",
  "invoice_number": "FV-2026-0001",
  "invoice_date": "2026-11-01",
  "due_date": "2026-12-01",
  "po_number": "PO-2026-0001",
  "line_items": [
    {
      "description": "Fictional component",
      "quantity": "2",
      "unit_price": "1250.00",
      "tax_rate": "18.00",
      "line_total": "2500.00"
    }
  ],
  "subtotal": "2500.00",
  "tax_amount": "450.00",
  "total": "2950.00",
  "bank_account_last4": "1234",
  "currency": "INR",
  "field_confidence": {
    "invoice_number": 0.98,
    "vendor_gstin": 0.91,
    "po_number": 0.99,
    "total": 0.97
  },
  "grounding": {
    "invoice_number": true,
    "vendor_gstin": true,
    "po_number": true,
    "total": true
  },
  "evidence": {
    "invoice_number": "Invoice No: FV-2026-0001",
    "vendor_gstin": "GSTIN: 27ABCDE1234F1Z5",
    "po_number": "PO Ref: PO-2026-0001",
    "total": "Grand Total: INR 2,950.00"
  },
  "extraction_warnings": []
}
```

Formatting rules:

- Dates: YYYY-MM-DD.
- Monetary values: two-decimal strings (no commas, no currency symbols).
- Missing values: null.
- Currency: `INR` when established by the document/context.

Use Pydantic to validate the output.

Never guess missing invoice values.

Never calculate missing totals or infer undocumented information.

## 8. Prompt Engineering

Maintain extraction prompts in prompts.py.

The prompt must:

- Request only valid JSON.
- Follow the agreed invoice schema.
- Extract information from supplied invoice text.
- Return null for missing fields.
- Never invent numbers.
- Never calculate missing values.
- Preserve line-item information.
- Use consistent date formatting.

If the LLM returns Markdown code fences, normalize the response before JSON validation.

## 9. Source Grounding and Confidence

This is a critical requirement.

For important extracted fields, verify that the extracted information is supported by the original invoice text.

Important fields:

- Invoice number.
- Vendor GSTIN.
- PO number.
- Total amount.

Normalize spaces and commas before text comparison where appropriate.

If an important field cannot be grounded in the source, assign a confidence score of 0.0.

Do not claim that text presence alone proves semantic correctness.

Use a Pydantic validation step to reject malformed structures.

Return confidence information in the agreed invoice format.

Person C uses LOW_CONFIDENCE to route uncertain invoices for review.

## 10. Caching

Implement deterministic invoice caching.

Use SHA-256 to fingerprint the original PDF.

Save extraction results under:

```text
data/cache/<fingerprint>.json
```

Expected behavior:

1. Calculate the PDF fingerprint.
2. Check whether a cached extraction exists.
3. Return the cached result if available.
4. Otherwise extract and validate the invoice.
5. Save the result.
6. Return the structured JSON.

Do not send the same unchanged invoice to the LLM repeatedly.

Cache invalidation must occur when the original file changes.

## 11. AI Explanations and Communication

Implement the following functions:

```python
def summarize_case(invoice, decision):
    ...
```

```python
def draft_vendor_email(invoice, decision):
    ...
```

```python
def draft_approver_reminder(invoice):
    ...
```

The case summary should contain two or three understandable sentences.

Vendor emails should politely explain the discrepancy and request a corrected invoice or credit note where appropriate.

Approver reminders should be short and professional.

The AI must receive the factual information from the decision JSON.

It must never:

- Change the decision.
- Invent amounts.
- Invent invoice details.
- Invent vendor information.
- Invent rule violations.
- Suggest that an unapproved invoice has been approved.

Validate generated text against the supplied facts.

If unsupported numerical claims are detected, use a fixed template instead.

## 12. Fallback Behaviour

The application must remain usable even when the AI provider is unavailable.

Create fallback templates for:

- Case summaries.
- Vendor emails.
- Approver reminders.

Handle:
- API timeouts.
- Rate limits.
- Invalid model output.
- Network failures.
- Missing API keys.

Do not let an AI failure crash the complete invoice-processing workflow.

## 13. Collaboration and Integration

Person A supplies:
- Invoice PDFs.
- Original invoice field values.
- Ground-truth data.
- Different invoice layouts and scans.

Person C consumes:
- extract_invoice(path).
- Structured invoice JSON.
- Confidence scores.
- Case summaries.
- Vendor email drafts.

Person D displays:
- Extracted invoice fields.
- Decision explanations.
- Email drafts.
- Confidence-related review information where exposed by the backend.

Maintain the agreed JSON contracts.

Coordinate any schema change with all members before implementation.

Deliver a rough working extract_invoice() early rather than waiting for perfect extraction accuracy.

## 14. Coding Standards

- Use modular Python.
- Add type hints.
- Keep LLM integration separate from PDF extraction.
- Keep prompts separate from application logic.
- Use environment variables.
- Avoid hardcoded paths.
- Validate external model responses.
- Log useful errors without exposing secrets.
- Avoid unnecessary repeated API calls.

## 15. Completion Criteria

Your work is complete when:

- Clean invoice PDFs are extracted correctly.
- Four scanned invoices can be processed.
- extract_invoice(path) returns the agreed structure.
- Pydantic validation works.
- Grounding checks work.
- Confidence scores are returned.
- SHA-256 caching works.
- Extraction accuracy is measured against Person A's truth data.
- Summaries and vendor emails work.
- Fallback templates work without AI access.
- All demo invoices have cached extraction results.

## 16. Final Instruction

Your job is to make the system understand invoices and communicate their problems.

Never become the financial decision engine.

The backend owns business rules and financial decisions.

**Extract accurately, explain honestly and never invent information.**