# Handoff: Person A → Person C (Backend & Financial Rules)

- **Sending Role:** Person A (Data Generation & Testing)
- **Receiving Role:** Person C (Rules & Backend — `backend/`)
- **Status:** Ready for Person C intake (CSVs, truth baseline, and safety-guarded reset ready; backend not yet implemented)

---

## 1. Read First

1. [AGENTS.md](../AGENTS.md)
2. [backend/AGENTS.md](../backend/AGENTS.md)
3. [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md)
4. [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md)
5. [.agents/skills/ap-financial-validation/SKILL.md](../.agents/skills/ap-financial-validation/SKILL.md)
6. [baton-pass/SHARED_HANDOFF.md](SHARED_HANDOFF.md)

---

## 2. Master CSV Datasets (Ready to Load)

| File | Count | Schema & Key Details |
|---|---:|---|
| [data/vendors.csv](../data/vendors.csv) | 10 rows | `vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email`. `is_msme` uses lowercase `true`/`false` strings—parse into Python `bool`. Two unknown vendors (`Malwa Hardware Syndicate`, `Konkan Bearings Enterprises`) are intentionally excluded from `vendors.csv` and appear only on `invoice_0033.pdf` & `invoice_0034.pdf`. |
| [data/purchase_orders.csv](../data/purchase_orders.csv) | 45 rows (40 POs) | Flattened line-per-row: `po_line_id, po_number, vendor_id, description, quantity, unit_price, total_amount, gst_rate`. Includes 5 two-line POs (`PO-2026-0003`, `0007`, `0012`, `0018`, `0022`). |
| [data/receipts.csv](../data/receipts.csv) | 45 rows | `receipt_id, po_number, po_line_id, description, quantity_received, received_date`. |
| [data/ground_truth.json](../data/ground_truth.json) | 40 entries | Master evaluation reference for tests (`tests/test_end_to_end.py`). Never read `ground_truth.json` inside runtime `backend/` decision logic. |

---

## 3. Canonical Distribution, Boundaries & Planted Rules

Target dataset outcome across the 40 invoices (`28 AUTO_APPROVE`, `11 FLAG`, `1 REJECT`):

- **28 `AUTO_APPROVE`:**
  - `invoice_0001.pdf`–`invoice_0023.pdf`: 23 clean digital invoices across 3 layouts.
  - `invoice_0024.pdf`–`invoice_0027.pdf`: 4 clean scanned invoices.
  - `invoice_0028.pdf`: **Exact `2.00%` price tolerance PASS** (`PO-2026-0028` unit price `1000.00` vs invoice `1020.00`). Must return `AUTO_APPROVE`.
- **11 `FLAG`:**
  - `invoice_0029.pdf`: **Exact `2.50%` boundary FLAG** (`PO-2026-0029` unit price `1000.00` vs invoice `1025.00` → `PRICE_MISMATCH`).
  - `invoice_0030.pdf` (`+15.00%`) & `invoice_0031.pdf` (`+20.00%`): `PRICE_MISMATCH`.
  - `invoice_0032.pdf`: `DUPLICATE_POSSIBLE` referencing `INV-DEMO-0002` (`invoice_0002.pdf`) — same vendor (`Narmada Precision Fasteners LLP`), same `total` (`"1088.00"`), same `invoice_date` (`"2026-10-09"`), different `invoice_number` (`"NPF/2026/1002-REV"`).
  - `invoice_0033.pdf`–`invoice_0034.pdf`: `VENDOR_UNKNOWN` (unknown fictional vendors; `po_number` `"PO-2026-9001"` / `"PO-2026-9002"` are unlinked).
  - `invoice_0035.pdf`: `PO_MISSING` (`po_number: null`). Ensure `LOW_CONFIDENCE` does not spuriously override or collide with clean `null` PO handling unless agreed in `DATA_CONTRACTS.md` §13.
  - `invoice_0036.pdf`–`invoice_0037.pdf`: `QTY_OVER_RECEIVED` (ordered/billed `50`/`40` vs `quantity_received` `30`/`25` in `receipts.csv`).
  - `invoice_0038.pdf`: `GSTIN_FORMAT` (malformed 13-char GSTIN `"27ABCDE1234F1"`).
  - `invoice_0039.pdf`: `MATHS_ERROR` (printed `total` is `"11170.00"` vs exact `subtotal + tax_amount` `"10920.00"`, `+₹250.00` discrepancy).
- **1 `REJECT`:**
  - `invoice_0040.pdf`: `DUPLICATE_EXACT` referencing `INV-DEMO-0001` (`invoice_0001.pdf`) — identical vendor, `invoice_number` (`"KIC/2026/1001"`), `invoice_date`, `po_number`, and `total`.

---

## 4. Critical Backend Implementation Requirements

- **Decimal & Exact Math:** Use Python `Decimal` quantized to `Decimal("0.01")` for all financial comparisons. `MATHS_ERROR` must compare currency-rounded line totals, subtotal, tax, and total **exactly**—do **not** implement an unexplained `₹1.00` tolerance.
- **Rule Precedence:** Any failed `REJECT` rule → `REJECT`; else any failed `FLAG` rule → `FLAG`; else `AUTO_APPROVE`. Never match an invoice as a duplicate of itself.
- **Reset Script Safety:** [generator/reset_demo.py](../generator/reset_demo.py) only removes `ap_employee.db` inside `data/` (enforcing demo-only path/filename guards) and SHA-256 `<64-hex>.json` cache files in `data/cache/`. Backend should keep its default local DB at `data/ap_employee.db` (`DATABASE_PATH` in `.env.example`).
- **Contract Alignment:** Follow [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md) and [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md) (`GET /health`, `POST /invoices/upload`, `POST /invoices/{invoice_id}/process`, paginated `GET /invoices`, `GET /invoices/{invoice_id}`, `POST /invoices/{invoice_id}/review`, `GET /stats`, `GET /audit/{invoice_id}`, `POST /invoices/{invoice_id}/send-email`).

---

## 5. What Must Not Be Changed Without Team Agreement

- Do not alter `data/*.csv`, `data/ground_truth.json`, `data/truth/*.json`, or `generator/` without coordinating with Person A.
- Do not change shared JSON keys, rule codes, enum values, or endpoint shapes without updating `docs/DATA_CONTRACTS.md` / `docs/API_CONTRACTS.md` and notifying Persons A, B, and D.

---

## 6. Pending Items & Concrete First Task for Person C

- **Pending:** Database tables, CSV loader (`load_data.py`), 10 deterministic rules, decision/routing/payment/audit modules, FastAPI endpoints, and Keploy API recording (blocked until endpoints run).
- **First Task:** Implement `backend/db.py` (SQLite schema per `docs/DATA_CONTRACTS.md` §12) and `backend/load_data.py` to ingest `data/vendors.csv` (parsing `"true"`/`"false"` `is_msme`), `data/purchase_orders.csv`, and `data/receipts.csv`, then verify `GET /health` reports `vendors_loaded: 10`.
