
---
name: invoice-pdf-ocr
description: >
  PDF invoice reading, text extraction, scanned document OCR, structured
  invoice extraction and extraction-quality validation for the AP project.
---

# Invoice PDF and OCR Processing

## Purpose

Convert supplier invoice PDFs into structured, validated invoice data.

## Technology

- PyMuPDF for PDF text extraction.
- Tesseract for OCR.
- Pillow for image processing.
- Pydantic for schema validation.
- Gemini or Groq for AI-assisted extraction.
- Python for deterministic preprocessing and validation.

## Processing Pipeline

1. Receive an invoice PDF.
2. Check that the document can be opened.
3. Extract embedded text using PyMuPDF.
4. Determine whether the document contains usable text.
5. If text is unavailable or insufficient, render pages as images.
6. Run OCR using Tesseract.
7. Prepare extracted text for the AI extraction stage.
8. Extract the required invoice fields.
9. Validate the extracted structure using Pydantic.
10. Return structured JSON with extraction confidence and warnings.

## Expected Invoice Information

Extract fields such as:

- Vendor name.
- Vendor GSTIN.
- Invoice number.
- Invoice date.
- Due date.
- Purchase order number.
- Line-item descriptions.
- Quantities.
- Unit prices.
- Tax values.
- Subtotal.
- Final total.
- Bank details where required by the agreed schema.

Use the exact field names in docs/DATA_CONTRACTS.md.

## Extraction Rules

- Never silently invent missing values.
- Represent unavailable information using the agreed null or missing-value convention.
- Preserve the original extracted text for debugging where appropriate.
- Distinguish OCR uncertainty from actual missing invoice information.
- Do not treat AI-generated values as verified facts.
- Validate all output against the shared schema.

## Confidence

Confidence should represent extraction reliability.

Low-confidence fields should be identified for human review.

Do not use confidence as a financial approval decision.

## AI Safety

The AI may:

- Extract information.
- Summarize discrepancies.
- Explain validation results.
- Draft vendor emails.

The AI must not:

- Approve invoices.
- Reject invoices.
- Override backend validation.
- Invent vendor records.
- Modify financial values to make an invoice appear valid.

## Caching

Cache completed extraction results when appropriate.

Use a stable document fingerprint such as SHA-256.

Ensure cached results are associated with the correct document and extraction version.

Never expose sensitive information in cache keys or logs.

## Failure Handling

Handle:

- Corrupted PDFs.
- Empty PDFs.
- Password-protected PDFs.
- Unreadable scans.
- OCR failures.
- LLM timeouts.
- Invalid JSON.
- Missing mandatory fields.
- Low-confidence extraction.

Return meaningful errors or warnings rather than silently continuing.

## Testing

Test both text-based and scanned invoices.

Include:

- Clean invoices.
- Multiple layouts.
- Rotated scans.
- Blurred scans.
- Missing fields.
- Incorrect OCR output.
- Invalid AI-generated JSON.
- API timeout and fallback behavior.

Compare extracted results against ground_truth.json.
