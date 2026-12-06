# Baton Pass — Cross-Role Handoff System

Baton Pass is the official operational handoff mechanism between roles in the **Accounts Payable AI Employee** repository.

## Purpose & Rules

1. **Official Cross-Role Handoff:** Whenever a role completes a milestone or unblocks a downstream teammate, the sending role creates or updates the relevant handoff document under `baton-pass/`.
2. **Evidence-Based Operational State:** Every handoff records actual implementation status, exact file paths, verified commands and test results, active interfaces/dependencies, assumptions, warnings, and concrete next actions. Do not claim unimplemented endpoints, untested features, or unexecuted checks as complete.
3. **Read Before Building Dependent Work:** Before implementing dependent work, each agent or contributor must read:
   - Root [AGENTS.md](../AGENTS.md)
   - Their own role instructions (`generator/AGENTS.md`, `extraction/AGENTS.md`, `backend/AGENTS.md`, or `ui/AGENTS.md`)
   - Shared contracts ([docs/DATA_CONTRACTS.md](../docs/DATA_CONTRACTS.md) and [docs/API_CONTRACTS.md](../docs/API_CONTRACTS.md))
   - [baton-pass/SHARED_HANDOFF.md](SHARED_HANDOFF.md) and their role-specific handoff file in `baton-pass/`
4. **Authority & Non-Duplication:** Root `AGENTS.md`, role `AGENTS.md` files, `docs/DATA_CONTRACTS.md`, and `docs/API_CONTRACTS.md` remain the sole technical authority. Baton Pass coordinates execution and status—it must never become a competing source of technical truth or override shared contracts.

## Current Directory Index

| File | Purpose |
|---|---|
| [README.md](README.md) | Baton Pass purpose, rules, and file index |
| [SHARED_HANDOFF.md](SHARED_HANDOFF.md) | Project-wide status, branch/commit metadata, contracts, deployment & commands |
| [PERSON_A_TO_B.md](PERSON_A_TO_B.md) | Person A → Person B handoff (40 PDFs, scans, truth schema, evaluation) |
| [PERSON_A_TO_C.md](PERSON_A_TO_C.md) | Person A → Person C handoff (CSVs, rules, boundaries, reset safety) |
| [PERSON_A_TO_D.md](PERSON_A_TO_D.md) | Person A → Person D handoff (dataset distribution, UI/API contract boundary) |
| [person%20c-a](person%20c-a) | Person C → Person A integration handoff and release-readiness response |
| [person%20c%20status](person%20c%20status) | Person C backend milestone status summary |
| [HANDOFF_TEMPLATE.md](HANDOFF_TEMPLATE.md) | Reusable template for Person B, C, and D handoffs |
