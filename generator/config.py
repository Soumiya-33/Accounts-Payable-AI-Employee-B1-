"""Shared constants, formatting helpers, and synthetic identifiers for Person A."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import random
import re

DEFAULT_SEED = 42
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"

CURRENCY_CODE = "INR"
MONEY_QUANT = Decimal("0.01")
GSTIN_PATTERN = re.compile(r"^[0-3][0-9][A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")

ALLOWED_PAYMENT_TERMS = (30, 45, 60)
ALLOWED_GST_RATES = (
    Decimal("5.00"),
    Decimal("12.00"),
    Decimal("18.00"),
    Decimal("28.00"),
)
STATE_CODES = ("27", "29", "07", "33", "24", "06", "09", "19")
ALPHA_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ALPHANUM_NONZERO = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ALPHANUM_ALL = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def quantize_money(value: Decimal) -> Decimal:
    """Round a Decimal monetary value to two decimal places using ROUND_HALF_UP."""
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def format_decimal_str(value: Decimal) -> str:
    """Format a Decimal as a two-decimal string without commas or currency symbols."""
    return f"{quantize_money(value):.2f}"


def generate_synthetic_gstin(rng: random.Random, state_code: str | None = None) -> str:
    """Generate a synthetic 15-character GSTIN matching the expected regex format.

    Note: Generated values are fictional test identifiers and never represent
    real GST registrations.
    """
    state = state_code if state_code is not None else rng.choice(STATE_CODES)
    pan_letters = "".join(rng.choice(ALPHA_UPPER) for _ in range(5))
    pan_digits = "".join(str(rng.randint(0, 9)) for _ in range(4))
    pan_last = rng.choice(ALPHA_UPPER)
    entity_code = rng.choice(ALPHANUM_NONZERO)
    check_char = rng.choice(ALPHANUM_ALL)
    gstin = f"{state}{pan_letters}{pan_digits}{pan_last}{entity_code}Z{check_char}"
    if not GSTIN_PATTERN.match(gstin):
        raise ValueError(f"Generated invalid synthetic GSTIN: {gstin}")
    return gstin
