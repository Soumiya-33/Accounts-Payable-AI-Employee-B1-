
---
name: synthetic-ap-data
description: >
  Generates deterministic synthetic vendors, purchase orders, goods receipts,
  supplier invoices, planted exceptions and ground-truth datasets for the
  Accounts Payable AI Employee. Use for all Person A data-generation tasks.
---

# Synthetic AP Data Generation

## Purpose

Generate realistic but entirely fictional accounts payable datasets for development, testing and demonstrations.

## Technology

Use:

- Python
- Faker
- ReportLab
- Pillow
- PyMuPDF
- pandas
- pytest
- random

## Non-Negotiable Data Rules

- Use synthetic data only.
- Never use real vendor identities.
- Never use real GSTINs.
- Never use real bank account numbers.
- Never use real supplier email addresses.
- Make generated data reproducible.
- Keep ground truth consistent with generated documents.

Use a fixed random seed:

```python
import random

random.seed(42)
```

Also seed Faker where applicable.

## Dataset Requirements

The project specification requires:

- 12 fictional vendors.
- 10 registered vendors.
- 2 unknown vendors used in exception invoices.
- Approximately 40 purchase orders.
- Corresponding goods receipts.
- 40 invoice PDFs.
- Three invoice layouts.
- Four scanned invoices.
- Ground-truth expected results.

## GSTIN Generation

Generate fake GSTIN values with the expected 15-character structure.

Structure:

- 2 digits: state code.
- 5 letters.
- 4 digits.
- 1 letter.
- 1 alphanumeric character.
- Z.
- 1 check character.

These values are synthetic and must never be presented as actual registered GSTINs.

## Invoice Generation

Each invoice should contain:

- Fictional vendor name.
- Fake GSTIN.
- Invoice number.
- Invoice date.
- Due date.
- PO number.
- Line-item descriptions.
- Quantities.
- Unit prices.
- Subtotal.
- GST.
- Final total.
- Synthetic bank details.

Use ReportLab to generate PDFs.

Use three visually different invoice layouts.

## Scanned Invoices

Create scanned-style versions using:

1. PDF page rendering.
2. Image conversion.
3. Slight rotation.
4. Mild blur or noise.
5. Saving the resulting page as an image-based PDF.

Keep scans readable enough for OCR evaluation.

## Ground Truth

Every generated invoice must have a matching expected record.

Ground truth should include:

- Invoice identifier.
- Expected vendor.
- Expected invoice number.
- Expected GSTIN.
- Expected PO number.
- Expected totals.
- Expected extraction fields.
- Expected decision.
- Expected exception reasons.

The exact JSON field names must follow docs/DATA_CONTRACTS.md once finalized.

## Dataset Integrity

Validate that:

- Every invoice has a unique internal ID.
- Duplicate test invoices are deliberately duplicated.
- Unknown vendors are absent from the registered vendor table.
- PO and receipt relationships are consistent.
- Planted errors are intentional.
- Ground truth matches the actual PDF contents.
- The dataset contains the required invoice count.

## Reproducibility

The same generator configuration and seed must produce the same dataset.

Provide a reset script when appropriate:

```bash
python generator/reset_demo.py
```

It must regenerate or restore the demo dataset without leaving stale records.

## Testing

Test:

- Vendor generation.
- GSTIN shape.
- PO generation.
- Receipt generation.
- PDF creation.
- Duplicate planting.
- Exception distribution.
- Ground-truth consistency.
- Repeated runs with the same seed.

## Output

Produce a concise dataset report containing:

- Vendor count.
- PO count.
- Receipt count.
- Invoice count.
- Exception distribution.
- Number of scanned invoices.
- Ground-truth validation result.
