# Synthetic AP Data Generator (Person A)

Deterministic synthetic data generator for the Accounts Payable AI Employee demo dataset. All vendors, GSTINs, bank account suffixes, email addresses (`.invalid`), purchase orders, receipts, and invoices are fictional.

## Outputs

Running the generator populates `data/`:

- `data/vendors.csv` — 10 registered synthetic vendors (`is_msme` encoded as lowercase `true`/`false`). Two additional unknown vendors are generated only on exception invoices and never written to `vendors.csv`.
- `data/purchase_orders.csv` — 40 flattened line-per-row purchase orders (45 PO lines with `po_line_id`).
- `data/receipts.csv` — 45 goods receipt records referencing `po_number` and `po_line_id`.
- `data/invoices/invoice_0001.pdf` … `invoice_0040.pdf` — 40 invoice PDFs across 3 ReportLab layouts, including 4 scanned 150 DPI image-based PDFs (`invoice_0024.pdf`–`invoice_0027.pdf`).
- `data/ground_truth.json` — Master truth file containing expected extraction payloads (`docs/DATA_CONTRACTS.md` §3), `expected_decision`, `expected_codes`, and `scenario`.
- `data/truth/invoice_0001.json` … `invoice_0040.json` — Per-invoice extraction truth files derived directly from the master records.

## Expected Demo Distribution (40 Invoices)

| Decision | Count | Scenarios |
|---|---:|---|
| `AUTO_APPROVE` | 28 | 23 clean digital + 4 clean scanned + 1 exact `2.00%` price-tolerance boundary pass (`invoice_0028.pdf`) |
| `FLAG` | 11 | 3 `PRICE_MISMATCH` (incl. `2.50%` boundary `invoice_0029.pdf`), 1 `DUPLICATE_POSSIBLE`, 2 `VENDOR_UNKNOWN`, 1 `PO_MISSING`, 2 `QTY_OVER_RECEIVED`, 1 `GSTIN_FORMAT`, 1 `MATHS_ERROR` (`> ₹10.00`) |
| `REJECT` | 1 | 1 `DUPLICATE_EXACT` (`invoice_0040.pdf`, duplicating `invoice_0001.pdf`) |

## Usage

From the repository root using the project virtual environment:

```powershell
# Generate synthetic dataset (default seed 42)
.venv\Scripts\python.exe -m generator.make_data

# Reset SQLite DB, clear extraction cache, and regenerate dataset
.venv\Scripts\python.exe -m generator.reset_demo

# Run generator verification tests
.venv\Scripts\pytest.exe tests\test_data_generation.py -v
```
