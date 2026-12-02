"""Deterministic synthetic Accounts Payable dataset generator (Person A)."""

from __future__ import annotations

import argparse
import csv
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
import random
import re
from typing import Any

from faker import Faker

from generator.config import (
    ALLOWED_GST_RATES,
    ALLOWED_PAYMENT_TERMS,
    CURRENCY_CODE,
    DEFAULT_DATA_DIR,
    DEFAULT_SEED,
    format_decimal_str,
    generate_synthetic_gstin,
    quantize_money,
)
from generator.layouts import render_invoice
from generator.make_scans import make_scans

REGISTERED_VENDOR_NAMES = (
    "Kaveri Industrial Components Pvt Ltd",
    "Narmada Precision Fasteners LLP",
    "Deccan Polymer Works",
    "Vindhya Packaging Solutions",
    "Sahyadri Electrical Systems",
    "Godavari Metal Craft Industries",
    "Chambal Logistics Supplies",
    "Aravalli Safety Equipment Co",
    "Satpura Office Automation",
    "Tungabhadra Paper Mills",
)

UNKNOWN_VENDOR_NAMES = (
    "Malwa Hardware Syndicate",
    "Konkan Bearings Enterprises",
)

ITEM_CATALOG: tuple[tuple[str, Decimal], ...] = (
    ("MS Hex Bolt M12x50 (Box of 100)", Decimal("450.00")),
    ("Industrial Bearing 6205-2RS", Decimal("320.00")),
    ("Corrugated Shipping Carton 18x14x12", Decimal("85.00")),
    ("PVC Copper Cable 2.5 sqmm (100m)", Decimal("1650.00")),
    ("Steel Flanged Coupling 50mm", Decimal("1250.00")),
    ("Hydraulic Hose Assembly 1/2 inch", Decimal("980.00")),
    ("Safety Helmet HDPE Class-E", Decimal("240.00")),
    ("Thermal Barcode Label Roll (1000 pcs)", Decimal("310.00")),
    ("Stainless Steel Valve DN25", Decimal("2200.00")),
    ("A4 Copier Paper 80GSM (Ream)", Decimal("260.00")),
)

BASE_DATE = date(2026, 10, 1)


def _vendor_slug(name: str) -> str:
    """Create a synthetic DNS-safe slug from a fictional vendor name."""
    tokens = [ch.lower() if ch.isalnum() else "-" for ch in name]
    collapsed = "".join(tokens)
    while "--" in collapsed:
        collapsed = collapsed.replace("--", "-")
    return collapsed.strip("-")[:28]


def _generate_vendors(rng: random.Random) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Generate 10 registered vendors and 2 unknown fictional vendors."""
    registered: list[dict[str, Any]] = []
    used_bank_last4: set[str] = set()

    def next_bank_last4() -> str:
        while True:
            candidate = f"{rng.randint(1000, 9999)}"
            if candidate not in used_bank_last4:
                used_bank_last4.add(candidate)
                return candidate

    for idx, name in enumerate(REGISTERED_VENDOR_NAMES, start=1):
        registered.append(
            {
                "vendor_id": f"V-{idx:03d}",
                "name": name,
                "gstin": generate_synthetic_gstin(rng),
                "is_msme": "true" if idx % 2 == 1 else "false",
                "payment_terms_days": ALLOWED_PAYMENT_TERMS[(idx - 1) % len(ALLOWED_PAYMENT_TERMS)],
                "bank_last4": next_bank_last4(),
                "email": f"ap-billing@{_vendor_slug(name)}.invalid",
            }
        )

    unknown: list[dict[str, Any]] = []
    for idx, name in enumerate(UNKNOWN_VENDOR_NAMES, start=1):
        unknown.append(
            {
                "vendor_id": f"V-UNK-{idx:02d}",
                "name": name,
                "gstin": generate_synthetic_gstin(rng),
                "is_msme": "false",
                "payment_terms_days": 30,
                "bank_last4": next_bank_last4(),
                "email": f"accounts@{_vendor_slug(name)}.invalid",
            }
        )

    return registered, unknown


def _generate_pos_and_receipts(
    rng: random.Random,
    vendors: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Generate 40 POs (flattened line-per-row) and matching goods receipts."""
    po_rows: list[dict[str, Any]] = []
    receipt_rows: list[dict[str, Any]] = []
    po_by_number: dict[str, list[dict[str, Any]]] = {}

    # Specific PO unit prices/quantities for deterministic boundary & slab coverage.
    fixed_specs: dict[int, tuple[int, Decimal, Decimal]] = {
        28: (10, Decimal("1000.00"), Decimal("18.00")),  # 2.00% pass boundary
        29: (10, Decimal("1000.00"), Decimal("18.00")),  # 2.50% flag boundary
        30: (20, Decimal("800.00"), Decimal("18.00")),   # +15.00% price mismatch
        31: (12, Decimal("1500.00"), Decimal("18.00")),  # +20.00% price mismatch
        36: (50, Decimal("600.00"), Decimal("18.00")),   # qty over received (recv 30)
        37: (40, Decimal("750.00"), Decimal("12.00")),   # qty over received (recv 25)
    }

    receipt_counter = 1
    for po_idx in range(1, 41):
        po_number = f"PO-2026-{po_idx:04d}"
        vendor = vendors[(po_idx - 1) % len(vendors)]
        po_date = BASE_DATE + timedelta(days=po_idx - 1)
        received_date = (po_date + timedelta(days=4)).isoformat()

        # Include a few 2-line POs among early clean cases (never on single-line test POs).
        num_lines = 2 if po_idx in (3, 7, 12, 18, 22) else 1
        lines: list[dict[str, Any]] = []

        for line_idx in range(1, num_lines + 1):
            po_line_id = f"{po_number}-L{line_idx}"
            if po_idx in fixed_specs and line_idx == 1:
                qty, unit_price, gst_rate = fixed_specs[po_idx]
                desc = ITEM_CATALOG[(po_idx + line_idx) % len(ITEM_CATALOG)][0]
            else:
                desc, base_price = ITEM_CATALOG[(po_idx + line_idx - 1) % len(ITEM_CATALOG)]
                # Scale certain clean POs to span <=50k, 50k-200k, and >200k approval slabs.
                if po_idx in (5, 15):
                    qty = 120
                    unit_price = Decimal("1000.00")
                elif po_idx in (10, 20):
                    qty = 150
                    unit_price = Decimal("1600.00")
                else:
                    qty = rng.choice((10, 20, 25, 40, 50))
                    unit_price = base_price
                gst_rate = ALLOWED_GST_RATES[(po_idx + line_idx) % len(ALLOWED_GST_RATES)]

            line_total = quantize_money(Decimal(qty) * unit_price)
            po_row = {
                "po_line_id": po_line_id,
                "po_number": po_number,
                "vendor_id": vendor["vendor_id"],
                "description": desc,
                "quantity": str(qty),
                "unit_price": format_decimal_str(unit_price),
                "total_amount": format_decimal_str(line_total),
                "gst_rate": format_decimal_str(gst_rate),
            }
            po_rows.append(po_row)
            lines.append(po_row)

            if po_idx == 36:
                qty_received = 30
            elif po_idx == 37:
                qty_received = 25
            else:
                qty_received = qty

            receipt_rows.append(
                {
                    "receipt_id": f"REC-2026-{receipt_counter:04d}",
                    "po_number": po_number,
                    "po_line_id": po_line_id,
                    "description": desc,
                    "quantity_received": str(qty_received),
                    "received_date": received_date,
                }
            )
            receipt_counter += 1

        po_by_number[po_number] = lines

    return po_rows, receipt_rows, po_by_number


def _compute_line_items_and_totals(
    po_lines: list[dict[str, Any]],
    *,
    unit_price_override: Decimal | None = None,
    total_offset: Decimal = Decimal("0.00"),
) -> tuple[list[dict[str, str]], str, str, str]:
    """Compute exact currency-rounded line items, subtotal, tax_amount, and total."""
    line_items: list[dict[str, str]] = []
    subtotal = Decimal("0.00")
    tax_amount = Decimal("0.00")

    for line in po_lines:
        qty = Decimal(line["quantity"])
        unit_price = unit_price_override if unit_price_override is not None else Decimal(line["unit_price"])
        gst_rate = Decimal(line["gst_rate"])
        line_total = quantize_money(qty * unit_price)
        line_tax = quantize_money(line_total * gst_rate / Decimal("100"))

        subtotal = quantize_money(subtotal + line_total)
        tax_amount = quantize_money(tax_amount + line_tax)

        line_items.append(
            {
                "description": line["description"],
                "quantity": str(int(qty)),
                "unit_price": format_decimal_str(unit_price),
                "tax_rate": format_decimal_str(gst_rate),
                "line_total": format_decimal_str(line_total),
            }
        )

    total = quantize_money(subtotal + tax_amount + total_offset)
    return (
        line_items,
        format_decimal_str(subtotal),
        format_decimal_str(tax_amount),
        format_decimal_str(total),
    )


def _build_extraction_payload(
    *,
    invoice_id: str,
    file_name: str,
    vendor_name: str,
    vendor_gstin: str,
    invoice_number: str,
    invoice_date: str,
    due_date: str,
    po_number: str | None,
    line_items: list[dict[str, str]],
    subtotal: str,
    tax_amount: str,
    total: str,
    bank_account_last4: str,
) -> dict[str, Any]:
    """Build a canonical extraction/truth dictionary matching docs/DATA_CONTRACTS.md §3."""
    has_po = po_number is not None
    return {
        "invoice_id": invoice_id,
        "file_name": file_name,
        "vendor_name": vendor_name,
        "vendor_gstin": vendor_gstin,
        "invoice_number": invoice_number,
        "invoice_date": invoice_date,
        "due_date": due_date,
        "po_number": po_number,
        "line_items": line_items,
        "subtotal": subtotal,
        "tax_amount": tax_amount,
        "total": total,
        "bank_account_last4": bank_account_last4,
        "currency": CURRENCY_CODE,
        "field_confidence": {
            "invoice_number": 1.0,
            "vendor_gstin": 1.0,
            "po_number": 1.0 if has_po else 0.0,
            "total": 1.0,
        },
        "grounding": {
            "invoice_number": True,
            "vendor_gstin": True,
            "po_number": has_po,
            "total": True,
        },
        "evidence": {
            "invoice_number": f"Invoice No: {invoice_number}",
            "vendor_gstin": f"GSTIN: {vendor_gstin}",
            "po_number": f"PO Number: {po_number}" if has_po else None,
            "total": f"Total: {CURRENCY_CODE} {total}",
        },
        "extraction_warnings": [] if has_po else ["PO number is not printed on the invoice."],
    }


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    """Write rows to CSV with UTF-8 encoding and consistent column ordering."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def generate_dataset(output_dir: Path = DEFAULT_DATA_DIR, seed: int = DEFAULT_SEED) -> dict[str, Any]:
    """Generate the complete 40-invoice synthetic dataset, CSVs, PDFs, and ground truth.

    Returns a concise summary dictionary of generated counts.
    """
    rng = random.Random(seed)
    fake = Faker("en_IN")
    fake.seed_instance(seed)

    # Touch Faker deterministically so synthetic metadata stays seeded if extended later.
    _ = fake.city()

    output_dir.mkdir(parents=True, exist_ok=True)
    invoices_dir = output_dir / "invoices"
    truth_dir = output_dir / "truth"
    invoices_dir.mkdir(parents=True, exist_ok=True)
    truth_dir.mkdir(parents=True, exist_ok=True)

    # Clean only designated synthetic invoice PDFs and truth files from previous runs.
    demo_pdf_pattern = re.compile(r"^invoice_\d{4}\.pdf$")
    demo_truth_pattern = re.compile(r"^invoice_\d{4}\.json$")
    for old_pdf in invoices_dir.iterdir():
        if old_pdf.is_file() and demo_pdf_pattern.match(old_pdf.name):
            old_pdf.unlink()
    for old_truth in truth_dir.iterdir():
        if old_truth.is_file() and demo_truth_pattern.match(old_truth.name):
            old_truth.unlink()

    registered_vendors, unknown_vendors = _generate_vendors(rng)
    vendor_by_id = {v["vendor_id"]: v for v in registered_vendors}
    po_rows, receipt_rows, po_by_number = _generate_pos_and_receipts(rng, registered_vendors)

    _write_csv(
        output_dir / "vendors.csv",
        ["vendor_id", "name", "gstin", "is_msme", "payment_terms_days", "bank_last4", "email"],
        registered_vendors,
    )
    _write_csv(
        output_dir / "purchase_orders.csv",
        ["po_line_id", "po_number", "vendor_id", "description", "quantity", "unit_price", "total_amount", "gst_rate"],
        po_rows,
    )
    _write_csv(
        output_dir / "receipts.csv",
        ["receipt_id", "po_number", "po_line_id", "description", "quantity_received", "received_date"],
        receipt_rows,
    )

    ground_truth: dict[str, Any] = {}
    scan_targets: list[Path] = []
    decision_counts = {"AUTO_APPROVE": 0, "FLAG": 0, "REJECT": 0}
    scenario_counts: dict[str, int] = {}

    for idx in range(1, 41):
        invoice_id = f"INV-DEMO-{idx:04d}"
        file_name = f"invoice_{idx:04d}.pdf"
        pdf_path = invoices_dir / file_name
        layout = ((idx - 1) % 3) + 1
        is_scanned = 24 <= idx <= 27

        # Default clean baseline from matching PO.
        po_number: str | None = f"PO-2026-{idx:04d}"
        po_lines = po_by_number.get(po_number, [])
        vendor = vendor_by_id[po_lines[0]["vendor_id"]] if po_lines else registered_vendors[0]

        inv_date = BASE_DATE + timedelta(days=idx + 6)
        due_date = inv_date + timedelta(days=int(vendor["payment_terms_days"]))
        vendor_prefix = "".join(word[0] for word in vendor["name"].split()[:3]).upper()
        invoice_number = f"{vendor_prefix}/2026/{1000 + idx}"

        unit_price_override: Decimal | None = None
        total_offset = Decimal("0.00")
        vendor_gstin = vendor["gstin"]
        vendor_name = vendor["name"]
        bank_last4 = vendor["bank_last4"]
        expected_decision = "AUTO_APPROVE"
        expected_codes: list[str] = []
        scenario = "clean_scanned" if is_scanned else "clean_digital"
        duplicate_of: str | None = None

        if idx == 28:
            # Exact 2.00% above PO -> must PASS (AUTO_APPROVE)
            unit_price_override = quantize_money(Decimal(po_lines[0]["unit_price"]) * Decimal("1.02"))
            scenario = "price_tolerance_boundary_2_00pct_pass"
        elif idx == 29:
            # Exact 2.50% above PO -> must FLAG (PRICE_MISMATCH)
            unit_price_override = quantize_money(Decimal(po_lines[0]["unit_price"]) * Decimal("1.025"))
            expected_decision = "FLAG"
            expected_codes = ["PRICE_MISMATCH"]
            scenario = "price_mismatch_boundary_2_50pct"
        elif idx == 30:
            unit_price_override = quantize_money(Decimal(po_lines[0]["unit_price"]) * Decimal("1.15"))
            expected_decision = "FLAG"
            expected_codes = ["PRICE_MISMATCH"]
            scenario = "price_mismatch_15pct"
        elif idx == 31:
            unit_price_override = quantize_money(Decimal(po_lines[0]["unit_price"]) * Decimal("1.20"))
            expected_decision = "FLAG"
            expected_codes = ["PRICE_MISMATCH"]
            scenario = "price_mismatch_20pct"
        elif idx == 32:
            # Possible duplicate of invoice_0002.pdf: same vendor, total, invoice_date; new invoice_number.
            orig = ground_truth["invoice_0002.pdf"]["expected_extraction"]
            vendor_name = orig["vendor_name"]
            vendor_gstin = orig["vendor_gstin"]
            invoice_number = f"{orig['invoice_number']}-REV"
            inv_date = date.fromisoformat(orig["invoice_date"])
            due_date = date.fromisoformat(orig["due_date"])
            po_number = orig["po_number"]
            po_lines = po_by_number[po_number]
            bank_last4 = orig["bank_account_last4"]
            expected_decision = "FLAG"
            expected_codes = ["DUPLICATE_POSSIBLE"]
            scenario = "duplicate_possible"
            duplicate_of = orig["invoice_id"]
        elif idx in (33, 34):
            unk_vendor = unknown_vendors[idx - 33]
            vendor_name = unk_vendor["name"]
            vendor_gstin = unk_vendor["gstin"]
            bank_last4 = unk_vendor["bank_last4"]
            vendor_prefix = "".join(word[0] for word in vendor_name.split()[:3]).upper()
            invoice_number = f"{vendor_prefix}/2026/{1000 + idx}"
            due_date = inv_date + timedelta(days=int(unk_vendor["payment_terms_days"]))
            po_number = f"PO-2026-900{idx - 32}"
            # Synthesize valid line item matching clean arithmetic.
            po_lines = [
                {
                    "description": ITEM_CATALOG[idx % len(ITEM_CATALOG)][0],
                    "quantity": "15",
                    "unit_price": "500.00",
                    "gst_rate": "18.00",
                }
            ]
            expected_decision = "FLAG"
            expected_codes = ["VENDOR_UNKNOWN"]
            scenario = "unknown_vendor"
        elif idx == 35:
            po_number = None
            expected_decision = "FLAG"
            expected_codes = ["PO_MISSING"]
            scenario = "missing_po"
        elif idx in (36, 37):
            # Receipt has fewer accepted units (30 / 25) than invoiced & ordered (50 / 40).
            expected_decision = "FLAG"
            expected_codes = ["QTY_OVER_RECEIVED"]
            scenario = "qty_over_received"
        elif idx == 38:
            # Malformed 13-char GSTIN for an otherwise valid registered vendor.
            vendor_gstin = "27ABCDE1234F1"
            expected_decision = "FLAG"
            expected_codes = ["GSTIN_FORMAT"]
            scenario = "invalid_gstin_format"
        elif idx == 39:
            # Intentional arithmetic discrepancy > Rs 10.00 (no arbitrary Rs 1 tolerance).
            total_offset = Decimal("250.00")
            expected_decision = "FLAG"
            expected_codes = ["MATHS_ERROR"]
            scenario = "maths_error"
        elif idx == 40:
            # Exact duplicate of invoice_0001.pdf: identical vendor, invoice_number, date, PO, totals.
            orig = ground_truth["invoice_0001.pdf"]["expected_extraction"]
            vendor_name = orig["vendor_name"]
            vendor_gstin = orig["vendor_gstin"]
            invoice_number = orig["invoice_number"]
            inv_date = date.fromisoformat(orig["invoice_date"])
            due_date = date.fromisoformat(orig["due_date"])
            po_number = orig["po_number"]
            po_lines = po_by_number[po_number]
            bank_last4 = orig["bank_account_last4"]
            expected_decision = "REJECT"
            expected_codes = ["DUPLICATE_EXACT"]
            scenario = "duplicate_exact"
            duplicate_of = orig["invoice_id"]

        line_items, subtotal, tax_amount, total = _compute_line_items_and_totals(
            po_lines,
            unit_price_override=unit_price_override,
            total_offset=total_offset,
        )

        extraction_payload = _build_extraction_payload(
            invoice_id=invoice_id,
            file_name=file_name,
            vendor_name=vendor_name,
            vendor_gstin=vendor_gstin,
            invoice_number=invoice_number,
            invoice_date=inv_date.isoformat(),
            due_date=due_date.isoformat(),
            po_number=po_number,
            line_items=line_items,
            subtotal=subtotal,
            tax_amount=tax_amount,
            total=total,
            bank_account_last4=bank_last4,
        )

        render_invoice(extraction_payload, pdf_path, layout=layout)
        if is_scanned:
            scan_targets.append(pdf_path)

        entry: dict[str, Any] = {
            "invoice_id": invoice_id,
            "file_name": file_name,
            "scenario": scenario,
            "layout": layout,
            "is_scanned": is_scanned,
            "expected_decision": expected_decision,
            "expected_codes": expected_codes,
            "expected_extraction": extraction_payload,
        }
        if duplicate_of is not None:
            entry["duplicate_of"] = duplicate_of

        ground_truth[file_name] = entry
        decision_counts[expected_decision] += 1
        scenario_counts[scenario] = scenario_counts.get(scenario, 0) + 1

        # Derive individual truth JSON directly from the master record.
        individual_truth_path = truth_dir / f"invoice_{idx:04d}.json"
        individual_truth_path.write_text(
            json.dumps(extraction_payload, indent=2) + "\n",
            encoding="utf-8",
        )

    make_scans(scan_targets, seed=seed)

    gt_path = output_dir / "ground_truth.json"
    gt_path.write_text(json.dumps(ground_truth, indent=2) + "\n", encoding="utf-8")

    return {
        "vendors_registered": len(registered_vendors),
        "vendors_unknown": len(unknown_vendors),
        "purchase_order_lines": len(po_rows),
        "purchase_orders": len(po_by_number),
        "receipts": len(receipt_rows),
        "invoices": len(ground_truth),
        "scanned_invoices": len(scan_targets),
        "decision_counts": decision_counts,
        "scenario_counts": scenario_counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic AP demo dataset.")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    summary = generate_dataset(output_dir=args.output_dir, seed=args.seed)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
