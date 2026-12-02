# Accounts Payable AI Employee

An educational team project that automates a synthetic accounts-payable workflow: invoice intake, data extraction, deterministic validation, exception routing, human review, payment scheduling simulation, and audit history.

> **Core principle:** AI reads. Python decides. Humans judge. Every step is explained.

This repository is a prototype for demonstration and learning. It is not production accounting software and must use fictional data only.

## 1. What the system does

1. Accepts an invoice PDF.
2. Extracts invoice fields using PDF text extraction and OCR/AI where needed.
3. Validates the extracted fields against vendor, purchase-order, and goods-receipt records.
4. Applies deterministic Python rules and produces `AUTO_APPROVE`, `FLAG`, or `REJECT`.
5. Explains the decision and identifies the required human action.
6. Allows an authorized reviewer to record a review decision.
7. Simulates payment scheduling and vendor-email sending.
8. Records processing, review, and simulated actions in an audit log.

The AI is not the financial decision-maker. If extraction fails or a field is uncertain, the system must expose that uncertainty instead of inventing a value.

## 2. Demo scope and expected distribution

The current agreed demo dataset contains **40 invoices**:

| Expected decision | Count |
|---|---:|
| `AUTO_APPROVE` | 28 |
| `FLAG` | 11 |
| `REJECT` | 1 |
| **Total** | **40** |

This distribution must agree across generated ground truth, backend results, dashboard metrics, accuracy reports, and the presentation.

## 3. Technology stack

- Python
- FastAPI
- SQLite
- Streamlit
- PyMuPDF and Tesseract OCR
- Gemini or Groq through a controlled extraction adapter
- Faker and ReportLab for synthetic data and PDF generation
- n8n for optional workflow orchestration
- pytest and Keploy for testing
- Render and Streamlit Community Cloud for demonstration deployment

The exact dependency versions belong in `requirements.txt` and should be pinned/verified by the team.

## 4. Repository layout

```text
.
├── .agents/
│   └── skills/
├── backend/
│   └── AGENTS.md
├── data/
├── docs/
│   ├── API_CONTRACTS.md
│   ├── DATA_CONTRACTS.md
│   ├── PROJECT_CONTEXT.md
│   ├── ARCHITECTURE.md
│   ├── IMPLEMENTATION_PLAN.md
│   └── TESTING_STRATEGY.md
├── extraction/
│   └── AGENTS.md
├── generator/
│   └── AGENTS.md
├── n8n/
├── tests/
├── ui/
│   └── AGENTS.md
├── .env.example
├── .gitignore
├── AGENTS.md
└── requirements.txt
```

Some planning documents may be added during the documentation phase. Do not assume a listed file exists until it is present in the repository.

## 5. Team ownership

| Person | Main responsibility |
|---|---|
| A | Synthetic data, vendors, POs, receipts, invoice PDFs, ground truth, generation tests |
| B | PDF/OCR extraction, AI extraction, schema validation, evidence and explanations |
| C | Database, deterministic rules, decisions, review workflow, payment schedule, audit, FastAPI |
| D | Streamlit UI, n8n integration, deployment, demo |

Role-specific instructions are in `generator/AGENTS.md`, `extraction/AGENTS.md`, `backend/AGENTS.md`, and `ui/AGENTS.md`.

## 6. Setup

### Prerequisites

- A supported Python 3 version installed.
- Git.
- Tesseract OCR installed and available on PATH if OCR is required.
- An API key for the selected LLM provider only if the AI extraction path is enabled.

### Clone and enter the repository

```bash
git clone https://github.com/walunjsahil33-hub/Accounts-Payable-AI-Employee-B1-.git
cd Accounts-Payable-AI-Employee-B1-
```

### Create and activate a virtual environment

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Configure environment

Copy `.env.example` to `.env` and fill only the values required by your local setup.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

macOS/Linux:

```bash
cp .env.example .env
```

Never commit `.env`. Do not place real invoice data, credentials, or real bank details in this project.

## 7. Running the project

The exact application entry points and commands must be confirmed in the implementation documents and code. Once implemented, the intended local workflow is:

1. Start the FastAPI backend.
2. Start the Streamlit frontend in a second terminal.
3. Generate or load the synthetic demo dataset.
4. Upload/process an invoice through the UI.
5. Review flagged invoices and inspect the audit trail.

Do not copy commands from this section until the corresponding entry-point files have been created and documented. The team must update this section with the verified commands as soon as the first runnable vertical slice exists.

## 8. Testing

The project uses pytest for unit and integration tests. Tests should cover:
- Synthetic data consistency and reproducibility.
- PDF extraction and OCR failure handling.
- Schema validation and missing/uncertain fields.
- Vendor, GSTIN-format, duplicate, PO, receipt, price, quantity, bank-change, and arithmetic rules.
- Decision and approval routing.
- Review state transitions.
- API validation, error responses, and audit ordering.
- UI/API integration where practical.

Run the test suite after the test configuration is added:

```bash
pytest
```

The exact lint/type-check commands should be added when the team selects and configures those tools.

## 9. Important business-rule limitations

- GSTIN checking is regex/format validation only, not government-registry verification.
- A 2% price variance is the current project assumption; exactly 2% is within tolerance.
- Approval thresholds are demonstration assumptions, not a statement of any real company's policy.
- MSME statutory payment deadlines require finance/legal confirmation and reliable vendor metadata before they can be treated as authoritative.
- Payment scheduling and email sending are simulations. No real funds are transferred and no real email is sent.

## 10. Security and data policy

**Use fictional data only.** Never commit real invoices, real vendor records, real GSTINs, bank account numbers, API keys, passwords, or other sensitive information.

Uploaded PDFs are untrusted. The backend must enforce file type and size checks, generate safe storage names, and avoid exposing local file paths.

## 11. Project status

This README is the project-level guide. The API and data contracts are the authoritative shared implementation interfaces. If code and contract documents disagree, raise the mismatch and resolve it with the team before changing shared behavior.
