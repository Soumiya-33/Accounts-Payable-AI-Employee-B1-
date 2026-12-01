"""Tests for Person A's deterministic synthetic AP data generator."""

from __future__ import annotations

from collections import Counter
import csv
from decimal import Decimal
import json
from pathlib import Path
import re

import pytest
import pymupdf

from generator.config import DEFAULT_DATA_DIR, GSTIN_PATTERN, quantize_money
from generator.make_data import UNKNOWN_VENDOR_NAMES, generate_dataset
from generator.reset_demo import reset_demo


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _parse_csv_bool(value: str) -> bool:
    if value == "true":
        return True
    if value == "false":
        return False
    raise AssertionError(f"Expected lowercase 'true' or 'false', got {value!r}")


def _reconcile_invoice_math(extraction: dict) -> Decimal:
    """Return absolute currency-rounded discrepancy against exact Decimal math (no Rs 1 tolerance)."""
    calc_subtotal = Decimal("0.00")
    calc_tax = Decimal("0.00")
    for line in extraction["line_items"]:
        qty = Decimal(line["quantity"])
        unit_price = Decimal(line["unit_price"])
        tax_rate = Decimal(line["tax_rate"])
        expected_line_total = quantize_money(qty * unit_price)
        assert Decimal(line["line_total"]) == expected_line_total
        calc_subtotal = quantize_money(calc_subtotal + expected_line_total)
        calc_tax = quantize_money(calc_tax + quantize_money(expected_line_total * tax_rate / Decimal("100")))

    assert Decimal(extraction["subtotal"]) == calc_subtotal
    assert Decimal(extraction["tax_amount"]) == calc_tax
    expected_total = quantize_money(calc_subtotal + calc_tax)
    return abs(Decimal(extraction["total"]) - expected_total)


def test_dataset_counts_and_decision_distribution() -> None:
    gt_path = DEFAULT_DATA_DIR / "ground_truth.json"
    assert gt_path.exists(), "data/ground_truth.json must exist"
    gt = json.loads(gt_path.read_text(encoding="utf-8"))

    assert len(gt) == 40
    decisions = Counter(entry["expected_decision"] for entry in gt.values())
    assert decisions == {"AUTO_APPROVE": 28, "FLAG": 11, "REJECT": 1}

    code_counts = Counter(code for entry in gt.values() for code in entry["expected_codes"])
    assert code_counts == {
        "PRICE_MISMATCH": 3,
        "DUPLICATE_POSSIBLE": 1,
        "VENDOR_UNKNOWN": 2,
        "PO_MISSING": 1,
        "QTY_OVER_RECEIVED": 2,
        "GSTIN_FORMAT": 1,
        "MATHS_ERROR": 1,
        "DUPLICATE_EXACT": 1,
    }


def test_every_pdf_and_truth_file_matches_master_ground_truth() -> None:
    gt = json.loads((DEFAULT_DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))
    invoices_dir = DEFAULT_DATA_DIR / "invoices"
    truth_dir = DEFAULT_DATA_DIR / "truth"

    pdfs = sorted(p.name for p in invoices_dir.glob("*.pdf"))
    assert len(pdfs) == 40
    assert set(pdfs) == set(gt.keys())

    layouts_seen: set[int] = set()
    scanned_pdfs: list[str] = []

    for file_name, entry in gt.items():
        pdf_path = invoices_dir / file_name
        assert pdf_path.exists()
        layouts_seen.add(entry["layout"])

        doc = pymupdf.open(pdf_path)
        try:
            assert doc.page_count == 1
            embedded_text = doc[0].get_text().strip()
        finally:
            doc.close()

        if entry["is_scanned"]:
            scanned_pdfs.append(file_name)
            assert len(embedded_text) < 50, f"Scanned PDF {file_name} should require OCR"
        else:
            assert len(embedded_text) >= 50, f"Digital PDF {file_name} should contain embedded text"

        truth_file = truth_dir / f"{Path(file_name).stem}.json"
        assert truth_file.exists()
        truth_payload = json.loads(truth_file.read_text(encoding="utf-8"))
        assert truth_payload == entry["expected_extraction"]

    assert layouts_seen == {1, 2, 3}
    assert len(scanned_pdfs) == 4


def test_vendors_pos_and_receipts_consistency() -> None:
    vendors = _read_csv(DEFAULT_DATA_DIR / "vendors.csv")
    pos = _read_csv(DEFAULT_DATA_DIR / "purchase_orders.csv")
    receipts = _read_csv(DEFAULT_DATA_DIR / "receipts.csv")
    gt = json.loads((DEFAULT_DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))

    assert len(vendors) == 10
    vendor_names = {v["name"] for v in vendors}
    vendor_ids = {v["vendor_id"] for v in vendors}

    for v in vendors:
        assert GSTIN_PATTERN.match(v["gstin"])
        assert isinstance(_parse_csv_bool(v["is_msme"]), bool)
        assert int(v["payment_terms_days"]) in (30, 45, 60)
        assert re.fullmatch(r"\d{4}", v["bank_last4"])
        assert v["email"].endswith(".invalid")

    # Unknown vendors must never appear in vendors.csv.
    for unknown_name in UNKNOWN_VENDOR_NAMES:
        assert unknown_name not in vendor_names

    assert len(pos) >= 40
    po_line_map: dict[str, dict[str, str]] = {}
    po_numbers: set[str] = set()
    for po in pos:
        assert po["vendor_id"] in vendor_ids
        po_line_map[po["po_line_id"]] = po
        po_numbers.add(po["po_number"])
        expected_amt = quantize_money(Decimal(po["quantity"]) * Decimal(po["unit_price"]))
        assert Decimal(po["total_amount"]) == expected_amt

    assert len(receipts) == len(pos)
    for rec in receipts:
        assert rec["po_number"] in po_numbers
        assert rec["po_line_id"] in po_line_map
        assert rec["description"] == po_line_map[rec["po_line_id"]]["description"]

    # Every non-unknown invoice vendor resolves to registered vendors.
    for entry in gt.values():
        ext = entry["expected_extraction"]
        if "VENDOR_UNKNOWN" in entry["expected_codes"]:
            assert ext["vendor_name"] not in vendor_names
        else:
            assert ext["vendor_name"] in vendor_names


def test_math_reconciliation_and_planted_exception_scenarios() -> None:
    pos = _read_csv(DEFAULT_DATA_DIR / "purchase_orders.csv")
    receipts = _read_csv(DEFAULT_DATA_DIR / "receipts.csv")
    gt = json.loads((DEFAULT_DATA_DIR / "ground_truth.json").read_text(encoding="utf-8"))

    po_by_number: dict[str, list[dict[str, str]]] = {}
    for po in pos:
        po_by_number.setdefault(po["po_number"], []).append(po)
    rec_by_line = {rec["po_line_id"]: Decimal(rec["quantity_received"]) for rec in receipts}

    seen_by_vendor_and_num: dict[tuple[str, str], str] = {}
    seen_by_vendor_total_date: dict[tuple[str, str, str], tuple[str, str]] = {}

    for entry in gt.values():
        ext = entry["expected_extraction"]
        codes = entry["expected_codes"]

        # Mathematical reconciliation (exact, zero Rs 1 tolerance).
        diff = _reconcile_invoice_math(ext)
        if "MATHS_ERROR" in codes:
            assert diff > Decimal("10.00")
        else:
            assert diff == Decimal("0.00"), f"Unexpected math discrepancy on {entry['file_name']}"

        # GSTIN format validation.
        if "GSTIN_FORMAT" in codes:
            assert not GSTIN_PATTERN.match(ext["vendor_gstin"])
        else:
            assert GSTIN_PATTERN.match(ext["vendor_gstin"])

        # Missing PO check.
        if "PO_MISSING" in codes:
            assert ext["po_number"] is None
        elif "VENDOR_UNKNOWN" not in codes:
            assert ext["po_number"] in po_by_number

        # Price tolerance boundary & mismatch checks.
        if entry["scenario"] == "price_tolerance_boundary_2_00pct_pass":
            po_price = Decimal(po_by_number[ext["po_number"]][0]["unit_price"])
            inv_price = Decimal(ext["line_items"][0]["unit_price"])
            pct = ((inv_price - po_price) / po_price) * Decimal("100")
            assert pct == Decimal("2.00")
            assert entry["expected_decision"] == "AUTO_APPROVE"

        if entry["scenario"] == "price_mismatch_boundary_2_50pct":
            po_price = Decimal(po_by_number[ext["po_number"]][0]["unit_price"])
            inv_price = Decimal(ext["line_items"][0]["unit_price"])
            pct = ((inv_price - po_price) / po_price) * Decimal("100")
            assert pct == Decimal("2.50")
            assert entry["expected_decision"] == "FLAG"
            assert codes == ["PRICE_MISMATCH"]

        # Excess quantity check against receipts.
        if "QTY_OVER_RECEIVED" in codes:
            po_line = po_by_number[ext["po_number"]][0]
            billed_qty = Decimal(ext["line_items"][0]["quantity"])
            recv_qty = rec_by_line[po_line["po_line_id"]]
            assert billed_qty > recv_qty

        # Duplicate exact & possible checks reference valid earlier invoices.
        v_key = (ext["vendor_name"], ext["invoice_number"])
        td_key = (ext["vendor_name"], ext["total"], ext["invoice_date"])
        if "DUPLICATE_EXACT" in codes:
            assert v_key in seen_by_vendor_and_num
            assert entry["duplicate_of"] == seen_by_vendor_and_num[v_key]
        elif "DUPLICATE_POSSIBLE" in codes:
            assert v_key not in seen_by_vendor_and_num
            assert td_key in seen_by_vendor_total_date
            assert entry["duplicate_of"] == seen_by_vendor_total_date[td_key][0]
        else:
            seen_by_vendor_and_num[v_key] = ext["invoice_id"]
            seen_by_vendor_total_date[td_key] = (ext["invoice_id"], ext["invoice_number"])


def test_deterministic_regeneration_produces_equivalent_output(tmp_path: Path) -> None:
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    summary_a = generate_dataset(output_dir=dir_a, seed=42)
    summary_b = generate_dataset(output_dir=dir_b, seed=42)
    assert summary_a == summary_b

    for rel_path in ("vendors.csv", "purchase_orders.csv", "receipts.csv", "ground_truth.json"):
        assert (dir_a / rel_path).read_text(encoding="utf-8") == (dir_b / rel_path).read_text(encoding="utf-8")

    for idx in range(1, 41):
        truth_rel = f"truth/invoice_{idx:04d}.json"
        assert (dir_a / truth_rel).read_text(encoding="utf-8") == (dir_b / truth_rel).read_text(encoding="utf-8")
        assert (dir_a / "invoices" / f"invoice_{idx:04d}.pdf").exists()


def test_reset_demo_clears_state_and_regenerates(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    cache_dir = data_dir / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    sha_cache = cache_dir / ("a" * 64 + ".json")
    sha_cache.write_text("{}", encoding="utf-8")
    unrelated_json = cache_dir / "notes.json"
    unrelated_json.write_text('{"keep": true}', encoding="utf-8")

    fake_db = tmp_path / "ap_employee.db"
    fake_db.write_text("stale", encoding="utf-8")

    result = reset_demo(data_dir=data_dir, db_path=fake_db, seed=42)
    assert result["db_removed"] is True
    assert result["cache_files_removed"] == 1
    assert not fake_db.exists()
    assert not sha_cache.exists()
    assert unrelated_json.exists()
    assert (data_dir / "ground_truth.json").exists()


def test_reset_demo_refuses_arbitrary_or_unsafe_database_paths(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # Non-designated filename inside allowed dir must be refused.
    unrelated_db = tmp_path / "production.db"
    unrelated_db.write_text("do-not-delete", encoding="utf-8")
    with pytest.raises(ValueError, match="Demo-only safety guard"):
        reset_demo(data_dir=data_dir, db_path=unrelated_db, seed=42)
    assert unrelated_db.exists()

    # Path outside allowed root via DATABASE_PATH env var must be refused.
    outside_db = tmp_path / "ap_employee.db"
    outside_db.write_text("do-not-delete", encoding="utf-8")
    monkeypatch.setenv("DATABASE_PATH", str(outside_db))
    with pytest.raises(ValueError, match="Demo-only safety guard"):
        reset_demo(data_dir=DEFAULT_DATA_DIR, db_path=None, seed=42)
    assert outside_db.exists()
