
# Synthetic Data Generation Rules

## Project Dataset

Target dataset: 40 invoices.

Registered vendors: 10.

Unknown vendors: 2.

Total fictional vendors: 12.

Purchase orders: approximately 40.

Goods receipts: corresponding to the purchase orders.

Invoice layouts: 3.

Scanned invoices: 4.

## Demo Outcome Target

The canonical demo dataset (`docs/DATA_CONTRACTS.md` & root `AGENTS.md`) requires:

| Decision | Target |
|---|---:|
| AUTO_APPROVE | 28 |
| FLAG | 11 |
| REJECT | 1 |
| Total | 40 |

Include:
- `vendors.csv` using lowercase `true`/`false` booleans for `is_msme`.
- Flattened line-per-row `purchase_orders.csv` with `po_line_id`.
- `receipts.csv` with `receipt_id` and `po_line_id`.
- Master `data/ground_truth.json` (and derived `data/truth/` files) matching `docs/DATA_CONTRACTS.md`.

Do not silently change the expected distribution.

## Required Planted Exceptions

Include examples of:

- Price higher than PO (including `2.00%` PASS within the 28 `AUTO_APPROVE`, and `2.50%` FLAG within the 11 `FLAG`).
- Exact duplicate invoice (`REJECT`) and possible duplicate invoice (`FLAG`), both referencing valid earlier invoices.
- Unknown vendor (`FLAG`).
- Missing PO number (`FLAG`).
- Quantity billed greater than quantity received (`FLAG`).
- Incorrect GSTIN format (`FLAG`).
- Invoice arithmetic mismatch > ₹10.00 under exact currency-rounded arithmetic (`FLAG`).

## Price Tolerance

The matching tolerance is 2%.

Exactly 2% must be treated as within tolerance if the specification defines the limit as inclusive.

Above 2% must be handled according to the approved business rules.

## Integrity

Every planted exception must have a matching ground-truth explanation.

Never create random errors that are not represented in ground_truth.json.

The final distribution must be reconciled before the full dataset is generated.
