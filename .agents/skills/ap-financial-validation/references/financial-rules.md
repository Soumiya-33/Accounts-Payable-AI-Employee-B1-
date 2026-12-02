
# AP Financial Rules Reference

## Matching Tolerance

Allowed price difference: 2%.

The tolerance boundary is inclusive unless the approved contract specifies otherwise.

## Approval Threshold Assumptions

| Invoice value | Approval role |
|---|---|
| Up to Rs 50,000 | AP Executive |
| Rs 50,001 to Rs 200,000 | Finance Manager |
| Above Rs 200,000 | Finance Head |

These are project assumptions and require stakeholder confirmation for real deployment.

## Core Checks

1. Vendor exists in registered vendor records.
2. GSTIN has the expected format.
3. Invoice is not a duplicate.
4. PO reference exists.
5. Invoice items match PO items.
6. Billed quantity does not exceed accepted receipt quantity.
7. Price variance is within the agreed tolerance.
8. Invoice arithmetic is correct.

## Important Limitations

- GSTIN format validation is not government registration verification.
- Fake vendor data must never be used to claim real vendor verification.
- AI extraction confidence is not an approval decision.
- MSME payment compliance must be reviewed by a qualified finance professional.

## Decision Categories

AUTO_APPROVE, FLAG and REJECT.

The exact condition-to-decision mapping belongs in the finalized shared project contracts.
