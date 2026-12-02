
---
name: ap-financial-validation
description: >
  Deterministic accounts payable validation and financial decision rules.
  Use when implementing or testing vendor validation, invoice matching,
  duplicate detection, approval decisions and payment scheduling.
---

# AP Financial Validation

## Core Principle

AI reads. Python decides. Humans judge.

All financial validation and approval decisions must be implemented in deterministic Python logic.

An LLM must never independently approve, reject or schedule payment for an invoice.

## Validation Sequence

1. Validate required invoice fields.
2. Check vendor existence.
3. Validate GSTIN format.
4. Detect duplicate invoices.
5. Validate purchase order reference.
6. Match invoice items with purchase order items.
7. Match billed quantities with goods receipts.
8. Compare prices and totals.
9. Apply the approved decision rules.
10. Generate an auditable decision record.

Follow the final shared API and data contracts.

## Monetary Calculations

Use Decimal for all financial values.

Never use binary floating-point arithmetic for invoice totals or financial comparisons.

Example:

```python
from decimal import Decimal

invoice_price = Decimal("1020.00")
po_price = Decimal("1000.00")

difference = abs(invoice_price - po_price)

percentage_difference = (
    difference / po_price
) * Decimal("100")
```

Handle zero or missing reference values explicitly.

## Three-Way Matching

Compare:

- Supplier invoice.
- Purchase order.
- Goods receipt.

Validate:

- Vendor and PO relationship.
- Item descriptions or identifiers.
- Ordered quantities.
- Received quantities.
- Billed quantities.
- Unit prices.
- Calculated totals.

The allowed price difference is 2%, subject to the finalized inclusive boundary rule.

## Duplicate Detection

A duplicate must not match itself.

Use an agreed combination of:

- Vendor identity.
- Invoice number.
- Relevant invoice identifiers.

Normalize comparison fields before matching.

## GSTIN Validation

Validate GSTIN structure and format.

A format check does not prove that a GSTIN is actually registered or belongs to the vendor.

Do not claim government verification unless a genuine verification service has been integrated.

## Decisions

The project uses these decision categories:

- AUTO_APPROVE
- FLAG
- REJECT

The exact mapping of individual business conditions to decisions must follow the approved shared rules.

Never invent or silently modify decision mappings.

## Human Review

Cases requiring judgment must be presented with:

- Invoice details.
- PO comparison.
- Receipt comparison.
- Exception reasons.
- Relevant calculations.
- Suggested next action.

Human approval and rejection must be recorded in the audit trail.

## Approval Routing

Use the approved approval thresholds from the project specification:

- Up to Rs 50,000: AP Executive.
- Rs 50,001 to Rs 200,000: Finance Manager.
- Above Rs 200,000: Finance Head.

Treat these as project assumptions, not universal accounting policy.

## Payment Scheduling

Calculate payment dates using the approved payment terms and due-date logic.

The 45-day MSME rule must be treated as a project rule requiring finance confirmation before being presented as legal compliance.

## Auditability

Every decision should record:

- Invoice identifier.
- Decision.
- Validation results.
- Exception reasons.
- Relevant financial values.
- Timestamp.
- Human action where applicable.

## Testing

Test all normal cases and boundary cases, including:

- Exact 2% difference.
- Slightly below 2%.
- Slightly above 2%.
- Duplicate invoices.
- Unknown vendors.
- Invalid GSTIN format.
- Missing PO.
- Excess billed quantity.
- Incorrect totals.
- Missing receipt.
- Zero-value reference price.

The expected result must come from the approved business rules, not an LLM prediction.
