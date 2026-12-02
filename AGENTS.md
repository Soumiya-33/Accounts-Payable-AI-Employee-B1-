# AGENTS.md

## 1. Project mission

Build an Accounts Payable AI Employee that processes **synthetic invoices only**. The system should extract invoice information, validate it against trusted records, make deterministic recommendations, explain those recommendations, route exceptions to people, and maintain an auditable history.

**Core principle: AI reads. Python decides. Humans judge. Every step is explained.**

The AI may extract, summarize, explain, and draft. It must not make financial decisions, invent missing invoice values, alter vendor bank details, or silently override deterministic validation results.

## 2. Read before changing code

Before implementation or a material change, read:

- `README.md`
- `docs/PROJECT_CONTEXT.md` (when present)
- `docs/ARCHITECTURE.md` (when present)
- `docs/DATA_CONTRACTS.md`
- `docs/API_CONTRACTS.md`
- `docs/IMPLEMENTATION_PLAN.md` (when present)
- `docs/TESTING_STRATEGY.md` (when present)
- The relevant role instructions in the folder you are changing
- Relevant skills in `.agents/skills/`

If a referenced document does not exist yet, do not pretend it does. Report the missing document and continue only when the missing information is not required for the task.

## 3. Team ownership

| Person | Folder / responsibility | Owns |
|---|---|---|
| A | `generator/`, shared test fixtures as agreed | Synthetic vendors, purchase orders, receipts, invoice PDFs, ground truth, data-generation tests |
| B | `extraction/` | PDF text/OCR extraction, AI-assisted structured extraction, evidence and confidence, extraction explanations |
| C | `backend/` | SQLite persistence, deterministic validation and decisions, review workflow, payment scheduling, audit log, FastAPI, canonical backend contracts |
| D | `ui/`, `n8n/` | Streamlit UI, workflow integration, deployment and demo presentation |

Role instructions live at exactly:

- `generator/AGENTS.md`
- `extraction/AGENTS.md`
- `backend/AGENTS.md`
- `ui/AGENTS.md`

Do not refer to old or alternate role-instruction filenames.

### Shared contract ownership

Person C maintains the canonical backend-facing API and persistence contracts. The shared JSON schemas in `docs/DATA_CONTRACTS.md` and endpoint definitions in `docs/API_CONTRACTS.md` are team contracts, not private implementation details.

Any person proposing a change to a shared field, enum, endpoint, status, or response shape must:
1. Describe the reason and impact.
2. Notify the other affected owners.
3. Update the relevant contract document after agreement.
4. Update producers, consumers, fixtures, and tests together.

Do not independently rename fields or introduce incompatible response shapes.

## 4. Architecture boundaries

- **Person A** creates reproducible synthetic source data and ground truth.
- **Person B** turns invoice files into structured extraction results with evidence.
- **Person C** validates extracted data against trusted records and produces deterministic outcomes.
- **Person D** presents the workflow and calls backend APIs.
- n8n is an integration/orchestration layer only. It must not contain financial decision logic.
- The UI must call the backend API. It must not read or write the SQLite database directly.
- The backend must not depend on Streamlit.
- Keep extraction, validation, decisioning, review, payment scheduling, and presentation as separate modules.

## 5. Non-negotiable engineering rules

### Financial correctness
- Use `Decimal` for money calculations. Do not use binary floating-point for financial comparisons.
- Quantize currency values to two decimal places at defined boundaries.
- Make tolerance rules explicit, tested at the boundary, and consistent across code and documentation.
- Never infer a missing PO, receipt, GSTIN, bank account, invoice number, date, or amount.
- Never change vendor bank details from invoice content.
- A scheduled payment is not a completed payment. Use `PAID_SCHEDULED` only to mean a payment has been scheduled, not paid.
- Approval thresholds and statutory payment rules are configurable project assumptions until confirmed by a finance/legal authority.

### AI and extraction
- Treat invoice PDFs and extracted text as untrusted input.
- Validate AI output against a strict schema before use.
- Preserve source evidence for important extracted fields where practical.
- Distinguish model confidence from source-grounding/evidence status.
- If OCR, model access, parsing, or schema validation fails, return an explicit extraction failure or low-confidence result. Do not fabricate substitute field values.
- AI-generated explanations must accurately reflect deterministic rule results. They must not create new reasons or reverse decisions.

### Security and privacy
- Use fictional data only. Do not commit real invoices, personal information, GSTINs, bank details, credentials, or API keys.
- Keep secrets in `.env`; commit only `.env.example` with placeholder values.
- Never log API keys, full bank account numbers, or unnecessary sensitive data.
- Validate uploaded files, enforce a configured size limit, use generated storage names, and prevent path traversal.
- Do not trust the uploaded filename or PDF contents.

### Quality
- Use clear module boundaries, type hints, docstrings for non-obvious logic, and useful error messages.
- Add tests for normal cases, invalid inputs, boundary values, and failure paths.
- Keep tests deterministic. Seed random data generation.
- Do not silently swallow exceptions.
- Avoid unnecessary abstractions and dependencies.
- Run relevant tests and format/lint checks before committing.

## 6. Canonical demo assumptions

The current agreed synthetic demo distribution is:

- 28 `AUTO_APPROVE`
- 11 `FLAG`
- 1 `REJECT`

Total: 40 invoices.

Use this distribution consistently in generated ground truth, dashboard statistics, accuracy reports, and the demo narrative. Do not revert to earlier alternative distributions without explicit team agreement.

Other project assumptions that require clear documentation:
- Price variance tolerance: 2%, with exactly 2% treated as within tolerance.
- Approval thresholds: up to ₹50,000 AP Executive; ₹50,001–₹200,000 Finance Manager; above ₹200,000 Finance Head.
- GSTIN validation is format validation only. It is not verification against a government registry.
- Any MSME statutory deadline calculation must be treated as provisional until finance/legal confirms the applicable rule and required vendor metadata.
- Mathematical reconciliation should use currency-rounded values and a documented rounding policy. Do not add an arbitrary unexplained ₹1 tolerance.

## 7. Git and collaboration

- Work on the agreed role branch: `a-data`, `b-ai`, `c-backend`, or `d-ui`.
- Keep commits focused and descriptive.
- Do not commit `.env`, generated databases, caches, temporary files, or real business data.
- Before merging, check for changes to shared contracts and coordinate with affected owners.
- Do not force-push shared branches.
- If branch strategy changes, update the README and tell the team.

## 8. Definition of done

A task is not complete merely because code was written. It is complete when:
- The implementation follows the agreed contracts.
- Relevant tests pass.
- Failure and boundary cases are handled.
- Documentation is updated when behavior or contracts change.
- No secrets or real data are included.
- The owner reports changed files, commands run, test results, and known limitations.
