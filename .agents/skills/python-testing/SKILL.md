
---
name: python-testing
description: >
  Guidelines for creating, modifying and running unit, integration and
  regression tests for the Accounts Payable AI Employee.
---

# Python Testing

## Purpose

Ensure every important application behavior is tested, reproducible and reliable.

## Testing Principles

- Test observable behavior first.
- Test public interfaces and outputs.
- Cover meaningful branches, errors and edge cases.
- Prefer deterministic tests.
- Avoid tests coupled to private implementation details.
- Reuse existing fixtures where appropriate.
- Do not add tests that merely duplicate existing coverage.

## Test Framework

Use pytest.

Run all tests:

```bash
pytest -v
```

Run tests quietly:

```bash
pytest -q
```

Run a specific test file:

```bash
pytest tests/test_invoice.py -v
```

Run a specific test:

```bash
pytest tests/test_invoice.py::test_invoice_validation -v
```

Run with coverage if pytest-cov is installed:

```bash
pytest --cov --cov-report=term-missing
```

## Recommended Test Organization

```text
tests/
├── conftest.py
├── test_data_generation.py
├── test_invoice_extraction.py
├── test_vendor_validation.py
├── test_duplicate_detection.py
├── test_three_way_matching.py
├── test_financial_rules.py
├── test_api.py
└── test_end_to_end.py
```

Coordinate test filenames with the existing project structure before creating them.

## Fixtures

Use conftest.py for shared fixtures.

Examples:

- Synthetic vendor records.
- Sample purchase orders.
- Goods receipts.
- Clean invoice data.
- Invalid invoice data.
- Temporary SQLite databases.
- Test API clients.

Use fixture injection rather than importing fixtures directly from conftest.py.

Keep reusable non-fixture helpers in normal Python modules.

## Unit Testing

Test individual components independently.

Examples:

- GSTIN format validation.
- Invoice total calculation.
- Duplicate detection.
- PO matching.
- Quantity matching.
- Decision classification.
- Payment-date calculation.

## Boundary Testing

Test:

- Exactly 2% price difference.
- Below 2% price difference.
- Above 2% price difference.
- Zero quantity.
- Missing purchase order.
- Duplicate invoice number.
- Unknown vendor.
- Invalid GSTIN.
- Incorrect invoice arithmetic.
- Missing mandatory fields.

## Integration Testing

Integration tests should verify communication between actual components.

Examples:

- PDF extraction to structured JSON.
- Extracted JSON to backend processing.
- Backend processing to SQLite.
- FastAPI endpoint to decision engine.
- Streamlit interface to backend API.

Mark integration tests clearly:

```python
import pytest

@pytest.mark.integration
def test_invoice_processing_flow():
    ...
```

External services must be mocked or safely skipped when credentials are unavailable.

Never make normal unit tests depend on a live LLM API.

## Mocking

Mock external boundaries:

- LLM providers.
- External email services.
- Network calls.
- Unavailable external services.

Do not mock the internal function whose behavior the test is supposed to verify.

## Synthetic Data Testing

Use reproducible random seeds.

Every generated invoice must have a known expected result.

Compare actual system outputs with ground_truth.json.

Report:

- Total invoices tested.
- Correct extraction results.
- Correct decisions.
- Incorrect decisions.
- Accuracy percentage.
- Failure details.

## Completion Requirements

Before marking a task complete:

1. Run relevant tests.
2. Resolve failures.
3. Check important edge cases.
4. Report skipped tests.
5. Never claim unexecuted tests passed.
