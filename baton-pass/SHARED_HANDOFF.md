# Shared Project Handoff — Accounts Payable AI Employee

> **Authoritative Principle:** AI reads. Python decides. Humans judge. Every step is explained.
> Baton Pass supplements—never replaces—root [AGENTS.md](../AGENTS.md), role `AGENTS.md` files, [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md), and [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md).

---

## 1. Current Project Status

| Role | Workspace | Status | Notes |
|---|---|---|---|
| **Person A** | `generator/`, `data/`, `tests/` | **COMPLETE (Verified)** | 40 synthetic PDFs, CSVs, truth files, safety-guarded `reset_demo.py`, 7/7 pytest passing |
| **Person B** | `extraction/` | **Not Started** | Unblocked; 40 PDFs & truth files ready; OCR testing pending |
| **Person C** | `backend/` | **Not Started** | Unblocked; CSVs & contracts ready |
| **Person D** | `ui/`, `n8n/` | **Not Started** | Can begin immediately with `ui/mock_api.py` against `docs/API_CONTRACTS.md` |

- **Active Git Branch:** `a-data`
- **Person A Handoff Commit Hash:** `Pending commit — to be recorded after Phase 5 commit`

---

## 2. Completed Person A Deliverables

- **Generator Package:** [generator/\_\_init\_\_.py](../generator/__init__.py), [generator/config.py](../generator/config.py), [generator/layouts.py](../generator/layouts.py), [generator/make_scans.py](../generator/make_scans.py), [generator/make_data.py](../generator/make_data.py), [generator/reset_demo.py](../generator/reset_demo.py), [generator/README.md](../generator/README.md)
- **Generated Dataset (`data/`):**
  - [data/vendors.csv](../data/vendors.csv) (10 registered vendors, lowercase `true`/`false` `is_msme`; 2 unknown vendors kept out of CSV)
  - [data/purchase_orders.csv](../data/purchase_orders.csv) (40 POs, 45 flattened lines with `po_line_id`)
  - [data/receipts.csv](../data/receipts.csv) (45 receipt rows with `receipt_id` and `po_line_id`)
  - `data/invoices/invoice_0001.pdf` … `invoice_0040.pdf` (3 layouts; `invoice_0024.pdf`–`invoice_0027.pdf` scanned at 150 DPI)
  - [data/ground_truth.json](../data/ground_truth.json) (master truth: `28 AUTO_APPROVE`, `11 FLAG`, `1 REJECT`)
  - `data/truth/invoice_0001.json` … `invoice_0040.json` (derived directly from `data/ground_truth.json`)
- **Tests & Tooling Config:** [tests/test_data_generation.py](../tests/test_data_generation.py) (`7/7` passing), [pyproject.toml](../pyproject.toml), [requirements.txt](../requirements.txt)
- **Legacy Cleanup:** Four old role `.txt` files archived in `docs/archive/legacy-role-instructions/`.

---

## 3. Shared Contracts & Role Ownership

- **Canonical Data Contract:** [docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md)
- **Canonical API Contract:** [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md)
- **Role Instructions:** [generator/AGENTS.md](../generator/AGENTS.md), [extraction/AGENTS.md](../extraction/AGENTS.md), [backend/AGENTS.md](../backend/AGENTS.md), [ui/AGENTS.md](../ui/AGENTS.md)

**Rules for Modifying Shared Contracts:**
1. Describe the reason and downstream impact before changing any field, enum, rule code, or endpoint.
2. Notify affected owners (A, B, C, D).
3. Update `docs/DATA_CONTRACTS.md` or `docs/API_CONTRACTS.md` upon agreement.
4. Update producers, consumers, fixtures, and tests together.

---

## 4. Integration Dependencies & Known Limitations

- **A → B:** Person B consumes `data/invoices/*.pdf` and evaluates against `data/truth/*.json` and `data/ground_truth.json`.
- **A → C:** Person C loads `data/vendors.csv`, `data/purchase_orders.csv`, and `data/receipts.csv` into SQLite and tests end-to-end decisions against `data/ground_truth.json`.
- **B → C:** Person C calls `extraction/` to convert uploaded PDFs into `docs/DATA_CONTRACTS.md` §3 payloads.
- **C → D:** Person D's Streamlit UI and `n8n` workflow consume Person C's FastAPI endpoints (`docs/API_CONTRACTS.md`).
- **Known Limitations (Current State):**
  - **OCR Verification Pending:** `invoice_0024.pdf`–`invoice_0027.pdf` were confirmed to have `< 50` embedded characters and look visually legible, but live Tesseract OCR recognition accuracy awaits Person B's implementation and Tesseract setup.
  - **Keploy Testing Pending:** Keploy API recording/replay cannot run until Person C implements the FastAPI backend.
  - **Sandbox Python Execution:** On this Windows host, `.venv\Scripts\python.exe` requires running outside the restricted sandbox because the base Python runtime in `AppData\Local\Python` is outside workspace sandbox permissions.

---

## 5. Exact Commands for Person A Dataset & Tests

```powershell
# Reset designated demo DB/cache and regenerate all 40 invoices, CSVs, and truth files (seed 42)
.venv\Scripts\python.exe -m generator.reset_demo

# Compile-check generator and tests
.venv\Scripts\python.exe -m compileall -q generator tests

# Run Person A test suite
.venv\Scripts\pytest.exe -v
```
