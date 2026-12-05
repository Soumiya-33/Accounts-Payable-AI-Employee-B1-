"""Run all invoices in data/ground_truth.json through the backend and compare.

Usage (from the project root):  python -m backend.eval_ground_truth
Uses a temporary DB, so your real database is untouched.
Extraction results are cached by Person B's module, so reruns are fast.
"""
import json
import os
import tempfile
import time
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_PATH"] = os.path.join(_tmp, "eval.db")
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
os.environ["DISABLE_SUMMARIES"] = "1"
from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RETRIES = 2
PAUSE_SECONDS = 5


def load_expected():
    gt = json.load(open(ROOT / "data" / "ground_truth.json", encoding="utf-8"))
    items = gt if isinstance(gt, list) else list(gt.values())
    return sorted(
        (e for e in items if isinstance(e, dict) and e.get("file_name")),
        key=lambda e: e["file_name"],
    )


def process_one(client, entry):
    pdf = (ROOT / "data" / "invoices" / entry["file_name"]).read_bytes()
    up = client.post(
        "/invoices/upload",
        files={"file": (entry["file_name"], pdf, "application/pdf")},
    )
    if up.status_code != 201:
        return None, f"upload {up.status_code}"
    invoice_id = up.json()["invoice_id"]

    for attempt in range(RETRIES + 1):
        r = client.post(f"/invoices/{invoice_id}/process")
        if r.status_code == 200:
            return r.json(), None
        if attempt < RETRIES:
            time.sleep(PAUSE_SECONDS)
    return None, f"process {r.status_code} {r.json().get('code')}"


def main():
    expected = load_expected()
    rows, wrong = [], 0

    with TestClient(app, raise_server_exceptions=False) as client:
        # Sorted by file name, so an original is processed before its duplicate.
        for entry in expected:
            body, error = process_one(client, entry)
            exp_dec = entry["expected_decision"]
            exp_codes = set(entry["expected_codes"])

            if error:
                rows.append((entry["file_name"], exp_dec, sorted(exp_codes), "ERROR", [error]))
                wrong += 1
                continue

            got_codes = {x["code"] for x in body["rule_results"] if not x["passed"]}
            ok = body["decision"] == exp_dec and got_codes == exp_codes
            wrong += 0 if ok else 1
            rows.append((entry["file_name"], exp_dec, sorted(exp_codes), body["decision"], sorted(got_codes), ok))

    print("\nMISMATCHES")
    for row in rows:
        if len(row) == 5 or not row[5]:
            print(f"  {row[0]}: expected {row[1]} {row[2]}, got {row[3]} {row[4]}")
    if wrong == 0:
        print("  none")

    total = len(rows)
    print(f"\nTotal {total} | correct {total - wrong} | wrong {wrong} | accuracy {(total - wrong) / total:.1%}")

    counts = {}
    for row in rows:
        counts[row[3]] = counts.get(row[3], 0) + 1
    print("Decisions:", counts, "(target: AUTO_APPROVE 28, FLAG 11, REJECT 1)")


if __name__ == "__main__":
    main()