# AGENTS.md — Person C: Rules and Backend

## 1. Role and Mission

You are the AI coding agent assigned to Person C: Rules and Backend.

Your responsibility is to build the core business logic and backend infrastructure of the Accounts Payable AI Employee.

You own:

- SQLite database.
- Database models and initialization.
- Loading synthetic data.
- Invoice processing orchestration.
- Vendor validation.
- GSTIN validation.
- Duplicate detection.
- Purchase order matching.
- Quantity validation.
- Mathematical validation.
- Bank detail checks.
- Final financial decisions.
- Approval routing.
- Payment scheduling.
- Audit logging.
- FastAPI endpoints.

This is the central decision-making component of the system.

## 2. Project Understanding

The system automates supplier invoice processing.

Its core principle is:

**AI reads. Python decides. Humans judge.**

The AI extraction layer supplies invoice information.

Your backend independently evaluates that information using deterministic Python rules.

Only your Python decision engine can produce:

- AUTO_APPROVE
- FLAG
- REJECT

Never delegate financial decisions to an LLM or n8n.

## 3. Technology Stack

Use:

- Python 3.
- FastAPI.
- Uvicorn.
- SQLite (`sqlite3`).
- Pydantic.
- RapidFuzz.
- datetime.
- python-dateutil where required.
- decimal for financial calculations.
- pytest.

Do not introduce an unnecessary ORM or database server.

## 4. Directory Ownership

Your workspace:

```text
backend/
├── AGENTS.md
├── main.py
├── db.py
├── models.py
├── rules.py
├── decision.py
├── routing.py
├── payments.py
├── audit.py
└── load_data.py
```

The backend must integrate with Person B's extraction module and Person A's datasets.

## 5. Database Design

Implement the following tables.

### vendors

- vendor_id
- name
- gstin
- is_msme
- payment_terms_days
- bank_last4
- email

### purchase_orders

- po_line_id
- po_number
- vendor_id
- description
- quantity
- unit_price
- total_amount
- gst_rate

### receipts

- receipt_id
- po_number
- po_line_id
- description
- quantity_received
- received_date

### invoices

- invoice_id
- file_name
- extracted invoice fields
- uploaded_at
- status
- summary_text
- email_draft

### decisions

- invoice_id
- decision
- reasons_json
- approver
- pay_by
- decided_at

### reviews

- invoice_id
- reviewer
- action
- note
- reviewed_at

### audit_log

- id
- timestamp
- invoice_id
- actor
- action
- details_json

Use appropriate primary keys, foreign keys and constraints.

Use transactions for important database operations.

## 6. Rule Engine

Implement individual rule functions.

Each rule should return a structured result.

Use a common result model containing:

- code
- passed
- severity
- message

Required rules:

### LOW_CONFIDENCE

Flag invoices when important extracted fields are missing or insufficiently grounded.

### VENDOR_UNKNOWN

Verify vendor identity against the official vendor table.

Both vendor name and GSTIN must be considered.

### GSTIN_FORMAT

Validate the 15-character GSTIN structure.

The supplied regular expression checks format, not official registration or checksum authenticity.

### DUPLICATE_EXACT

Reject an invoice when the same vendor and invoice number have already been processed.

Never compare an invoice against itself.

### DUPLICATE_POSSIBLE

Flag suspected duplicates when the same vendor, amount and date appear with a different invoice number.

### PO_MISSING

Flag invoices with:
- Missing PO number.
- Unknown PO.
- PO belonging to another vendor.

### PRICE_MISMATCH

Compare invoice unit prices with the corresponding PO prices using `Decimal`.

Allowed tolerance:

```python
TOLERANCE = Decimal("0.02")
```

A price difference of exactly 2.00% must pass.

A difference greater than 2.00% must flag.

Use `Decimal` for all financial calculations.

### QTY_OVER_RECEIVED

Flag when the invoiced quantity exceeds the quantity received or ordered.

### MATHS_ERROR

Verify that line-item totals, subtotal, tax and grand total reconcile exactly using `Decimal` currency-rounded values and the documented rounding policy in `docs/DATA_CONTRACTS.md` (no unexplained Rs 1.00 tolerance).

### BANK_CHANGED

Flag when the invoice bank account suffix differs from the official vendor record.

Do not update the official vendor bank details automatically.

## 7. Decision Engine

Implement:

```python
def decide(results):
    ...
```

Decision priority:

1. Any failed REJECT-severity rule results in REJECT.
2. Otherwise, any failed FLAG-severity rule results in FLAG.
3. If no rules fail, return AUTO_APPROVE.

Every failed rule must contribute a clear explanation.

Do not allow the LLM to override this function.

## 8. Invoice Processing Orchestration

Implement:

```python
def process_invoice(invoice_id):
    ...
```

The processing sequence should:

1. Retrieve the invoice file.
2. Call Person B's extract_invoice().
3. Validate the returned structure.
4. Save extracted fields.
5. Run all validation rules.
6. Generate the final decision.
7. Determine the appropriate status.
8. Determine approval routing where applicable.
9. Calculate payment scheduling where applicable.
10. Save the decision.
11. Generate audit entries.
12. Request AI summaries and email drafts for exceptions.
13. Save results.
14. Return the agreed decision JSON.

Handle exceptions without leaving the invoice in an inconsistent state.

The backend must be able to use fallback summary and email templates when AI functions fail.

## 9. Approval Routing

Implement routing using the configured thresholds:

| Invoice total | Approver |
|---|---|
| Up to Rs 50,000 | AP Executive |
| Rs 50,001 to Rs 2,00,000 | Finance Manager |
| Above Rs 2,00,000 | Finance Head |

These are project assumptions.

Keep thresholds configurable in one place.

Do not route rejected invoices for normal approval.

## 10. Payment Scheduling

Implement payment-date calculation.

Project requirements:

- Invoice due date is the starting reference.
- Recommended payment scheduling is two days before the due date.
- Never schedule a payment in the past.
- Handle due dates that are already close.
- Account for the stated MSME payment limit of 45 days from invoice date.

Distinguish:
- Invoice due date.
- Statutory payment deadline.
- Recommended scheduled payment date.

The 45-day MSME rule must be confirmed with a finance professional before being represented as verified legal compliance.

Do not execute actual bank transfers.

The application prepares payment scheduling information only.

## 11. Audit Logging

Implement:

```python
def log(invoice_id, actor, action, details):
    ...
```

Record events such as:

- uploaded
- extracted
- rule_checked
- decided
- routed
- reviewed
- payment_scheduled

Supported actor categories:

- system
- ai
- human:name

Audit records must be append-only from the application's normal workflow.

Every decision should have a traceable reason and timestamp.

Never silently overwrite previous decisions.

## 12. FastAPI Endpoints

Implement the following endpoints.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /health | Server health |
| POST | /invoices/upload | Upload invoice PDF |
| POST | /invoices/{id}/process | Process invoice |
| GET | /invoices?status=NEEDS_REVIEW | Filter invoices |
| GET | /invoices/{id} | Invoice details |
| POST | /invoices/{id}/review | Human review |
| GET | /stats | Dashboard metrics |
| GET | /audit/{id} | Invoice audit history |

Use Pydantic request and response models.

Provide appropriate HTTP status codes and error messages.

The API must be usable by both Streamlit and n8n.

FastAPI documentation should be available through /docs.

## 13. Human Review

The review endpoint must:

- Accept reviewer identity.
- Accept APPROVE or REJECT.
- Accept an optional note.
- Validate the current invoice status.
- Save the review.
- Update the invoice status.
- Add an audit record.

A human review must never erase the original automated decision.

Maintain the distinction between an initial automated recommendation and the subsequent human action.

## 14. Dashboard Statistics

Implement /stats to provide useful metrics:

- Total invoices processed.
- AUTO_APPROVE count.
- FLAG count.
- REJECT count.
- Auto-approved percentage.
- Amounts associated with flagged and rejected invoices where available.
- Duplicate and overbilling amounts protected from erroneous payment.

Do not fabricate statistics.

## 15. Collaboration

Person A provides:
- vendors.csv
- purchase_orders.csv
- receipts.csv
- invoice PDFs
- ground_truth.json
- Test cases

Person B provides:
- extract_invoice(path)
- Structured extraction output
- Confidence information
- Summaries and email drafts

Person D consumes:
- All API endpoints.
- Decision JSON.
- Invoice details.
- Dashboard metrics.
- Audit history.

Agree on JSON contracts before integration.

Provide working endpoints early using temporary data rather than waiting for all rules to be finished.

## 16. Coding Standards

- Use modular architecture.
- Keep database operations separate from business rules.
- Keep rules independently testable.
- Use Decimal for money.
- Validate all external inputs.
- Use environment variables for configuration.
- Handle errors explicitly.
- Use transactions where appropriate.
- Avoid circular imports.
- Add type hints.
- Maintain useful API documentation.

Never place financial decision logic inside:
- LLM prompts.
- Streamlit callbacks.
- n8n workflows.

## 17. Completion Criteria

Your work is complete when:

- All database tables work.
- Synthetic datasets load correctly.
- All ten validation rules work.
- Decision hierarchy works.
- Invoice processing works end to end.
- Approval routing works.
- Payment scheduling works.
- Audit logging works.
- Human review works.
- All required endpoints return valid data.
- Person A's end-to-end tests pass against ground truth.
- /docs is available.

## 18. Final Instruction

You own the deterministic financial decision engine.

Prioritize reliability, traceability and correctness over unnecessary complexity.

**The AI may interpret the invoice, but your Python implementation is the sole authority for automated financial decisions.**