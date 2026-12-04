# Extraction Accuracy Report

Invoices evaluated: **40** (invoice_0001.pdf, invoice_0002.pdf, invoice_0003.pdf, invoice_0004.pdf, invoice_0005.pdf, invoice_0006.pdf, invoice_0007.pdf, invoice_0008.pdf, invoice_0009.pdf, invoice_0010.pdf, invoice_0011.pdf, invoice_0012.pdf, invoice_0013.pdf, invoice_0014.pdf, invoice_0015.pdf, invoice_0016.pdf, invoice_0017.pdf, invoice_0018.pdf, invoice_0019.pdf, invoice_0020.pdf, invoice_0021.pdf, invoice_0022.pdf, invoice_0023.pdf, invoice_0024.pdf, invoice_0025.pdf, invoice_0026.pdf, invoice_0027.pdf, invoice_0028.pdf, invoice_0029.pdf, invoice_0030.pdf, invoice_0031.pdf, invoice_0032.pdf, invoice_0033.pdf, invoice_0034.pdf, invoice_0035.pdf, invoice_0036.pdf, invoice_0037.pdf, invoice_0038.pdf, invoice_0039.pdf, invoice_0040.pdf)

## Per-Field Accuracy

| Field | Digital Invoices | Scanned Invoices (0024-0027) |
|---|---:|---:|
| `vendor_name` | 36/36 (100.0%) | 3/4 (75.0%) |
| `vendor_gstin` | 36/36 (100.0%) | 2/4 (50.0%) |
| `invoice_number` | 36/36 (100.0%) | 4/4 (100.0%) |
| `invoice_date` | 36/36 (100.0%) | 4/4 (100.0%) |
| `due_date` | 36/36 (100.0%) | 4/4 (100.0%) |
| `po_number` | 36/36 (100.0%) | 4/4 (100.0%) |
| `subtotal` | 36/36 (100.0%) | 4/4 (100.0%) |
| `tax_amount` | 36/36 (100.0%) | 3/4 (75.0%) |
| `total` | 36/36 (100.0%) | 4/4 (100.0%) |
| `currency` | 36/36 (100.0%) | 4/4 (100.0%) |
| `bank_account_last4` | 36/36 (100.0%) | 4/4 (100.0%) |
| `line_items_count` | 36/36 (100.0%) | 4/4 (100.0%) |
| `line_item.description` | 41/41 (100.0%) | 4/4 (100.0%) |
| `line_item.quantity` | 41/41 (100.0%) | 4/4 (100.0%) |
| `line_item.unit_price` | 41/41 (100.0%) | 4/4 (100.0%) |
| `line_item.tax_rate` | 41/41 (100.0%) | 4/4 (100.0%) |
| `line_item.line_total` | 41/41 (100.0%) | 4/4 (100.0%) |

## Separate Checks: Confidence, Grounding & Warnings

| Key Field | `field_confidence` Match | `grounding` Match |
|---|---:|---:|
| `invoice_number` | 40/40 (100.0%) | 40/40 (100.0%) |
| `vendor_gstin` | 39/40 (97.5%) | 39/40 (97.5%) |
| `po_number` | 40/40 (100.0%) | 40/40 (100.0%) |
| `total` | 40/40 (100.0%) | 40/40 (100.0%) |

- **Non-empty `extraction_warnings` when truth is empty:** 1
  - `invoice_0025.pdf`: ['Vendor GSTIN is not printed on the invoice.']
- **Empty `extraction_warnings` when truth is non-empty:** 0

## Wrong Values

| File | Field | Extracted | Expected |
|---|---|---|---|
| `invoice_0025.pdf` | `vendor_name` | `"Sahyadr Electrical I Systems"` | `"Sahyadri Electrical Systems"` |
| `invoice_0025.pdf` | `vendor_gstin` | `null` | `"27VHYJC3164OOZA"` |
| `invoice_0026.pdf` | `tax_amount` | `"2688.09"` | `"2688.00"` |
| `invoice_0027.pdf` | `vendor_gstin` | `"OSIUWRH5030ZLZP"` | `"09IUWRH5030ZLZP"` |

## Failed Extractions

None.
