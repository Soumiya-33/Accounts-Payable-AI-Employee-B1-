
---
name: python-engineering
description: >
  Project-wide Python engineering workflow for the Accounts Payable AI Employee.
  Use when creating, modifying, reviewing or debugging Python source code.
---

# Python Engineering Workflow

## Purpose

Build maintainable, modular and testable Python code for the Accounts Payable AI Employee.

This skill is adapted from Microsoft's Python Development workflow. Its repository-specific instructions have been replaced with this project's architecture.

## Before Editing

1. Read the root AGENTS.md if available.
2. Read the nearest role-specific AGENTS.md.
3. Inspect the existing source files and understand their responsibilities.
4. Check the shared data and API contracts in docs/.
5. Identify which team member owns the affected module.
6. Inspect existing tests before changing behavior.

## Project Architecture

The application uses:

- Python 3
- FastAPI for backend APIs
- SQLite for persistence
- Pydantic for validation and shared schemas
- Streamlit for the user interface
- PyMuPDF for PDF text extraction
- Tesseract for OCR
- Faker and ReportLab for synthetic data and invoice PDFs
- pytest for automated testing

## Engineering Principles

- Prefer small, focused modules.
- Use descriptive function and variable names.
- Add type hints to public functions.
- Use Pydantic models at API and data-validation boundaries.
- Keep financial calculations separate from presentation logic.
- Keep AI extraction separate from deterministic business rules.
- Use Decimal for monetary calculations.
- Avoid duplicated business logic.
- Handle expected failures explicitly.
- Avoid unnecessary abstractions and premature optimization.

## Separation of Responsibilities

AI is responsible for:
- Reading invoice documents.
- Extracting information.
- Generating explanations.
- Drafting vendor communications.

Python is responsible for:
- Vendor validation.
- GSTIN format validation.
- Duplicate detection.
- Purchase-order matching.
- Goods-receipt matching.
- Financial calculations.
- Approval decisions.
- Payment-date calculations.
- Audit logging.

Humans are responsible for reviewing cases requiring judgment.

Never allow an LLM response to directly determine an invoice's financial approval or rejection.

## Parallel Development

The four roles are:

- Person A: synthetic data and testing.
- Person B: AI extraction and explanations.
- Person C: backend and financial rules.
- Person D: interface, automation and deployment.

Do not modify another member's owned module without coordination.

Do not silently change shared field names, JSON structures or API endpoints.

## Implementation Workflow

1. Understand the requirement.
2. Inspect existing implementation.
3. Identify affected modules and contracts.
4. Propose the smallest suitable change.
5. Implement the change.
6. Add or update relevant tests.
7. Run targeted validation.
8. Report changed files and test results.

## Safety

- Never hardcode API keys.
- Never commit .env files.
- Use synthetic financial information only.
- Never invent real vendor identities or GSTINs.
- Never log secrets or sensitive credentials.

## Completion Report

After implementation, report:

- What changed.
- Which files changed.
- Which tests were run.
- Whether tests passed.
- Any unresolved issues.
