"""Shared pytest fixtures with isolated SQLite DB and upload storage."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from backend import db as backend_db
from backend import load_data as backend_load_data
from backend import main as backend_main


@pytest.fixture()
def isolated_backend_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> dict[str, Path]:
    """Configure an isolated temp SQLite database and upload directory.

    Seeds the official synthetic CSV master data without touching data/ap_employee.db.
    """
    db_path = tmp_path / "test_ap_employee.db"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("DISABLE_SUMMARIES", "1")
    monkeypatch.setattr(backend_db, "DATABASE_PATH", db_path)
    monkeypatch.setattr(backend_main, "UPLOAD_DIR", upload_dir)

    backend_db.init_db()
    backend_load_data.load_all_data()
    return {"db_path": db_path, "upload_dir": upload_dir}


@pytest.fixture()
def seeded_sample_db(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """Create a fresh isolated SQLite database with minimal deterministic test master rows."""
    db_path = tmp_path / "sample_rules.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_path))
    monkeypatch.setattr(backend_db, "DATABASE_PATH", db_path)
    backend_db.init_db()

    with backend_db.get_db() as conn:
        conn.execute(
            """
            INSERT INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
            VALUES ('V001', 'Alpha Industrial Supplies', '27AABCU9603R1ZM', 0, 30, '4321', 'alpha@example.invalid')
            """
        )
        conn.execute(
            """
            INSERT INTO vendors (vendor_id, name, gstin, is_msme, payment_terms_days, bank_last4, email)
            VALUES ('V002', 'Beta Precision Works', '29AADCB2230M1Z2', 1, 30, '9876', 'beta@example.invalid')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_orders (po_number, vendor_id)
            VALUES ('PO-1001', 'V001')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_orders (po_number, vendor_id)
            VALUES ('PO-2001', 'V002')
            """
        )
        conn.execute(
            """
            INSERT INTO purchase_order_lines (
                po_line_id, po_number, description, quantity, unit_price, total_amount, gst_rate
            )
            VALUES ('POL-1001-1', 'PO-1001', 'Industrial Widget', '10.00', '100.00', '1000.00', '18')
            """
        )
        conn.execute(
            """
            INSERT INTO receipts (receipt_id, po_number, po_line_id, description, quantity_received, received_date)
            VALUES ('REC-1001-1', 'PO-1001', 'POL-1001-1', 'Industrial Widget', '10.00', '2026-11-05')
            """
        )

    return db_path


@pytest.fixture()
def api_client(isolated_backend_env: dict[str, Path]) -> Iterator[TestClient]:
    """Provide a FastAPI TestClient wired to an isolated temporary DB and upload dir."""
    with TestClient(backend_main.app, raise_server_exceptions=False) as client:
        yield client
