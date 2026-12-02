"""Reset the synthetic AP demo state cleanly and deterministically."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re

from generator.config import DEFAULT_DATA_DIR, DEFAULT_SEED, PROJECT_ROOT
from generator.make_data import generate_dataset

ALLOWED_DEMO_DB_NAMES = frozenset({"ap_employee.db"})
SHA256_CACHE_FILE_PATTERN = re.compile(r"^[0-9a-f]{64}\.json$")


def _validate_demo_data_dir(data_dir: Path, *, allow_external: bool) -> Path:
    """Ensure the target data directory is safe for demo reset operations."""
    resolved = data_dir.resolve()
    if resolved.is_symlink():
        raise ValueError(f"Refusing to reset symlinked data directory: {data_dir}")
    if not allow_external:
        canonical_data = DEFAULT_DATA_DIR.resolve()
        if not resolved.is_relative_to(canonical_data):
            raise ValueError(
                f"Demo-only safety guard: data_dir '{resolved}' must reside within '{canonical_data}'."
            )
    return resolved


def _validate_demo_db_path(db_path: Path, allowed_root: Path) -> Path:
    """Ensure only the explicitly designated demo SQLite database can be deleted."""
    resolved_db = db_path.resolve()
    if resolved_db.is_symlink():
        raise ValueError(f"Refusing to delete symlinked database path: {db_path}")
    if resolved_db.name not in ALLOWED_DEMO_DB_NAMES:
        raise ValueError(
            f"Demo-only safety guard: refusing to delete non-demo database '{resolved_db.name}'. "
            f"Allowed names: {sorted(ALLOWED_DEMO_DB_NAMES)}."
        )
    if not resolved_db.is_relative_to(allowed_root.resolve()):
        raise ValueError(
            f"Demo-only safety guard: database '{resolved_db}' is outside allowed root '{allowed_root}'."
        )
    return resolved_db


def _clear_database(db_path: Path) -> bool:
    """Remove the designated demo SQLite DB file if present."""
    if db_path.exists() and db_path.is_file():
        db_path.unlink()
        return True
    return False


def _clear_extraction_cache(cache_dir: Path) -> int:
    """Remove only SHA-256 cached extraction JSON files (<64-hex>.json) if present."""
    if not cache_dir.exists():
        return 0
    removed = 0
    for cached_file in cache_dir.iterdir():
        if cached_file.is_file() and not cached_file.is_symlink():
            if SHA256_CACHE_FILE_PATTERN.match(cached_file.name):
                cached_file.unlink()
                removed += 1
    return removed


def reset_demo(
    *,
    data_dir: Path = DEFAULT_DATA_DIR,
    db_path: Path | None = None,
    seed: int = DEFAULT_SEED,
) -> dict[str, object]:
    """Reset designated demo artifacts (DB & SHA-256 cache) and regenerate the 40-invoice dataset."""
    is_default_data_dir = data_dir.resolve() == DEFAULT_DATA_DIR.resolve()
    resolved_data_dir = _validate_demo_data_dir(data_dir, allow_external=not is_default_data_dir)
    allowed_db_root = DEFAULT_DATA_DIR.resolve() if is_default_data_dir else resolved_data_dir.parent

    if db_path is None:
        env_db = os.getenv("DATABASE_PATH", "data/ap_employee.db")
        candidate = Path(env_db)
        raw_db = candidate if candidate.is_absolute() else PROJECT_ROOT / candidate
        allowed_db_root = DEFAULT_DATA_DIR.resolve()
    else:
        raw_db = db_path

    safe_db_path = _validate_demo_db_path(raw_db, allowed_db_root)
    db_removed = _clear_database(safe_db_path)
    cache_removed = _clear_extraction_cache(resolved_data_dir / "cache")
    summary = generate_dataset(output_dir=resolved_data_dir, seed=seed)

    return {
        "db_removed": db_removed,
        "cache_files_removed": cache_removed,
        "dataset": summary,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Reset synthetic AP demo dataset and state.")
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    safe_data_dir = _validate_demo_data_dir(args.data_dir, allow_external=False)
    result = reset_demo(data_dir=safe_data_dir, seed=args.seed)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
