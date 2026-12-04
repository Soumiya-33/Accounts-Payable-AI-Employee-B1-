"""Plain-English case summaries, vendor emails, and approver reminders with safe fallbacks."""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
import hashlib
import json
import logging
import os
import re
from typing import Any

from dotenv import load_dotenv

from extraction.llm import GEMINI_MODEL, GROQ_MODEL, ask_llm
from extraction.settings import CACHE_DIR

logger = logging.getLogger(__name__)

MAX_RESPONSE_CHARS = 1500

_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_DATE_RE = re.compile(r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")
_DISALLOWED_APPROVAL_RE = re.compile(
    r"\b(?:has been approved|is approved|approved for payment|will be paid|"
    r"payment (?:is |has been )?scheduled|promise(?:d|s)? (?:to )?pay|we will pay)\b",
    re.IGNORECASE,
)

_RULE_SUMMARY_TEMPLATES: dict[str, str] = {
    "PRICE_MISMATCH": "The invoiced unit price differs from the purchase order beyond allowed tolerance.",
    "QTY_OVER_RECEIVED": "The invoiced quantity exceeds the accepted goods-receipt quantity.",
    "DUPLICATE_EXACT": "An exact duplicate invoice from the same vendor with the same invoice number already exists.",
    "DUPLICATE_POSSIBLE": "A possible duplicate invoice with matching vendor, amount, and date was found.",
    "VENDOR_UNKNOWN": "The supplier could not be matched to a registered vendor record.",
    "PO_MISSING": "The purchase order reference is missing, unknown, or belongs to a different vendor.",
    "GSTIN_FORMAT": "The printed vendor GSTIN fails the 15-character format check.",
    "MATHS_ERROR": "The invoice line totals, subtotal, tax, and grand total do not reconcile.",
    "BANK_CHANGED": "The bank account last-four digits on the invoice differ from the registered vendor record.",
    "LOW_CONFIDENCE": "One or more decision-critical fields have missing, ungrounded, or low extraction confidence.",
}

_RULE_EMAIL_ACTIONS: dict[str, str] = {
    "PRICE_MISMATCH": "Please review the unit price against our purchase order and share a corrected invoice or credit note.",
    "QTY_OVER_RECEIVED": "Please verify the billed quantity against delivered receipts and send a revised invoice or credit note for the excess quantity.",
    "DUPLICATE_EXACT": "Our records show this invoice number has already been submitted; please confirm whether this is a duplicate submission.",
    "DUPLICATE_POSSIBLE": "Our records show a prior invoice with the same amount and date; please clarify whether this is a separate billing or a duplicate.",
    "VENDOR_UNKNOWN": "Your vendor details are not yet matched in our registered vendor list; please confirm your registered business name and GSTIN.",
    "PO_MISSING": "Please provide the valid purchase order number for this invoice or issue a corrected invoice quoting the PO reference.",
    "GSTIN_FORMAT": "The GSTIN printed on the invoice does not match the standard 15-character format; please issue a corrected tax invoice.",
    "MATHS_ERROR": "The line totals, subtotal, tax, and grand total do not reconcile mathematically; please send a corrected invoice.",
    "BANK_CHANGED": "The bank account suffix on this invoice differs from our vendor master record; please confirm your registered bank details through our verification process.",
    "LOW_CONFIDENCE": "Some key fields on the submitted document were unclear or missing; please resend a clear copy of the invoice.",
}


def _read_rule_field(rule: Any, key: str, default: Any = None) -> Any:
    """Read a field from either a dict or a Pydantic/object RuleResult."""
    if isinstance(rule, dict):
        return rule.get(key, default)
    return getattr(rule, key, default)


def _clean_scalar(value: Any) -> str | None:
    """Convert non-empty scalars to stripped strings; return None for blank/null."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def _build_facts(invoice: dict[str, Any], decision: dict[str, Any] | None = None) -> dict[str, Any]:
    """Extract only allowed factual fields from invoice and decision dicts."""
    inv = invoice if isinstance(invoice, dict) else {}
    dec = decision if isinstance(decision, dict) else {}

    failed_rules: list[dict[str, str]] = []
    for raw_rule in dec.get("rule_results") or []:
        if _read_rule_field(raw_rule, "passed", True) is False:
            failed_rules.append({
                "code": str(_read_rule_field(raw_rule, "code", "UNKNOWN_RULE") or "UNKNOWN_RULE"),
                "severity": str(_read_rule_field(raw_rule, "severity", "FLAG") or "FLAG"),
                "message": str(_read_rule_field(raw_rule, "message", "") or ""),
            })

    return {
        "invoice_id": _clean_scalar(inv.get("invoice_id")),
        "vendor_name": _clean_scalar(inv.get("vendor_name")),
        "invoice_number": _clean_scalar(inv.get("invoice_number")),
        "invoice_date": _clean_scalar(inv.get("invoice_date")),
        "due_date": _clean_scalar(inv.get("due_date")),
        "po_number": _clean_scalar(inv.get("po_number")),
        "total": _clean_scalar(inv.get("total")),
        "currency": _clean_scalar(inv.get("currency")),
        "decision": _clean_scalar(dec.get("decision")),
        "status": _clean_scalar(dec.get("status")),
        "required_approver": _clean_scalar(dec.get("required_approver")),
        "failed_rules": failed_rules,
    }


def _active_model_name() -> str:
    """Return the active LLM model name without exposing secrets."""
    load_dotenv()
    provider = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    return GROQ_MODEL if provider == "groq" else GEMINI_MODEL


def _cache_key(fn_name: str, facts: dict[str, Any], prompt_text: str, model_name: str) -> str:
    """Compute SHA-256 key from function name, facts, prompt text, and model name."""
    material = json.dumps(
        {
            "function": fn_name,
            "facts": facts,
            "prompt": prompt_text,
            "model": model_name,
        },
        sort_keys=True,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _load_cached_text(key: str) -> str | None:
    """Load cached AI-written text if present."""
    cache_file = CACHE_DIR / f"summary_{key}.json"
    if not cache_file.is_file():
        return None
    try:
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        text = data.get("text") if isinstance(data, dict) else None
        if isinstance(text, str) and text.strip():
            return text
    except (OSError, json.JSONDecodeError, TypeError):
        return None
    return None


def _save_cached_text(key: str, text: str) -> None:
    """Persist validated AI-written text to CACHE_DIR."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        cache_file = CACHE_DIR / f"summary_{key}.json"
        cache_file.write_text(json.dumps({"text": text}, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.warning("Could not write summary cache: %s", exc)


def _facts_corpus(facts: dict[str, Any]) -> str:
    """Build a single text string of all allowed scalar values and failed rule messages."""
    parts: list[str] = []
    for key in (
        "invoice_id",
        "vendor_name",
        "invoice_number",
        "invoice_date",
        "due_date",
        "po_number",
        "total",
        "currency",
        "decision",
        "status",
        "required_approver",
    ):
        val = facts.get(key)
        if val:
            parts.append(str(val))
    for rule in facts.get("failed_rules") or []:
        parts.append(rule.get("code", ""))
        parts.append(rule.get("severity", ""))
        parts.append(rule.get("message", ""))
    return "\n".join(parts)


def _allowed_numbers_and_dates(facts: dict[str, Any]) -> tuple[set[str], set[Decimal], set[str]]:
    """Extract all numbers (raw and Decimal) and dates present in facts and rule messages."""
    corpus = _facts_corpus(facts)
    raw_nums: set[str] = set()
    dec_nums: set[Decimal] = set()

    for token in _NUMBER_RE.findall(corpus):
        clean = token.replace(",", "")
        raw_nums.add(clean)
        try:
            dec_nums.add(Decimal(clean))
        except InvalidOperation:
            pass

    dates = set(_DATE_RE.findall(corpus))
    return raw_nums, dec_nums, dates


def _is_valid_ai_text(text: str, facts: dict[str, Any], *, require_subject: bool = False) -> bool:
    """Verify AI output is non-empty, unfenced, safely grounded in facts, and valid."""
    if not isinstance(text, str):
        return False
    stripped = text.strip()
    if not stripped or len(stripped) > MAX_RESPONSE_CHARS or "```" in stripped:
        return False

    if require_subject:
        lines = stripped.splitlines()
        if len(lines) < 3:
            return False
        if not lines[0].startswith("Subject:") or not lines[0][len("Subject:") :].strip():
            return False
        if lines[1].strip() != "" or not "\n".join(lines[2:]).strip():
            return False

    if facts.get("decision") != "AUTO_APPROVE" and _DISALLOWED_APPROVAL_RE.search(stripped):
        return False

    raw_nums, dec_nums, allowed_dates = _allowed_numbers_and_dates(facts)

    for found_date in _DATE_RE.findall(stripped):
        if found_date not in allowed_dates:
            return False

    for token in _NUMBER_RE.findall(stripped):
        clean = token.replace(",", "")
        if clean in raw_nums:
            continue
        try:
            if Decimal(clean) in dec_nums:
                continue
        except InvalidOperation:
            pass
        return False

    return True


def _display_invoice(facts: dict[str, Any]) -> str:
    return facts.get("invoice_number") or facts.get("invoice_id") or "this invoice"


def _display_vendor(facts: dict[str, Any]) -> str:
    return facts.get("vendor_name") or "the vendor"


def _display_amount(facts: dict[str, Any]) -> str:
    total = facts.get("total")
    if not total:
        return "an unspecified amount"
    currency = facts.get("currency") or "INR"
    return f"{currency} {total}"


def _template_summarize_case(facts: dict[str, Any]) -> str:
    inv = _display_invoice(facts)
    vendor = _display_vendor(facts)
    amount = _display_amount(facts)
    failed = facts.get("failed_rules") or []
    decision = facts.get("decision") or "PENDING"

    if not failed:
        return (
            f"Invoice {inv} from {vendor} for {amount} has no failed validation rules "
            f"(decision: {decision}). No exception review is needed."
        )

    issue_parts: list[str] = []
    for rule in failed:
        code = rule["code"]
        msg = rule["message"].strip()
        base = _RULE_SUMMARY_TEMPLATES.get(code, "")
        if msg and base:
            issue_parts.append(f"{code}: {base} ({msg})")
        elif msg:
            issue_parts.append(f"{code}: {msg}")
        elif base:
            issue_parts.append(f"{code}: {base}")
        else:
            issue_parts.append(code)

    approver_note = (
        f" Assigned reviewer: {facts['required_approver']}."
        if facts.get("required_approver")
        else ""
    )
    return (
        f"Invoice {inv} from {vendor} for {amount} received decision {decision}. "
        f"Issues found: {'; '.join(issue_parts)}.{approver_note}"
    )


def _template_vendor_email(facts: dict[str, Any]) -> str:
    inv = _display_invoice(facts)
    vendor = _display_vendor(facts)
    amount = _display_amount(facts)
    failed = facts.get("failed_rules") or []
    decision = facts.get("decision")

    if decision == "AUTO_APPROVE" or not failed:
        return (
            f"Subject: Invoice {inv} — No Action Required\n\n"
            f"Dear {vendor},\n\n"
            f"Invoice {inv} for {amount} passed our automated validation checks. "
            "No action or revised document is required from your side.\n\n"
            "Regards,\nAccounts Payable Team"
        )

    bullet_lines: list[str] = []
    action_lines: list[str] = []
    for rule in failed:
        code = rule["code"]
        msg = rule["message"].strip() or _RULE_SUMMARY_TEMPLATES.get(code, "Validation issue found.")
        bullet_lines.append(f"- {code}: {msg}")
        action = _RULE_EMAIL_ACTIONS.get(code)
        if action and action not in action_lines:
            action_lines.append(action)

    if not action_lines:
        action_lines.append(
            "Please review the discrepancy above and share a corrected invoice or credit note if applicable."
        )

    return (
        f"Subject: Action Required on Invoice {inv}\n\n"
        f"Dear {vendor},\n\n"
        f"We reviewed invoice {inv} for {amount} and found the following issue(s):\n"
        + "\n".join(bullet_lines)
        + "\n\n"
        + " ".join(action_lines)
        + "\n\nRegards,\nAccounts Payable Team"
    )


def _template_approver_reminder(facts: dict[str, Any]) -> str:
    inv = _display_invoice(facts)
    vendor = _display_vendor(facts)
    amount = _display_amount(facts)
    approver = facts.get("required_approver") or "Reviewer"
    failed = facts.get("failed_rules") or []

    if failed:
        codes = ", ".join(r["code"] for r in failed)
        detail = f"Flagged rules: {codes}."
    else:
        detail = f"Decision: {facts.get('decision') or 'PENDING'}."

    return (
        f"Reminder for {approver}: Invoice {inv} from {vendor} ({amount}) needs your attention.\n"
        f"{detail}\n"
        "Please review the case in the Accounts Payable queue when available."
    )


def _build_prompt(kind: str, facts: dict[str, Any]) -> str:
    """Build a strict, fact-only prompt for summarize_case, vendor email, or reminder."""
    facts_json = json.dumps(facts, indent=2)
    if kind == "summarize_case":
        task = "Write 2 to 3 clear sentences in simple English summarizing this invoice case for a finance reviewer."
    elif kind == "draft_vendor_email":
        task = (
            "Write a polite vendor email about the discrepancy. "
            "The VERY FIRST line MUST be 'Subject: <short subject>', followed by one blank line, then the email body. "
            "Ask politely for a corrected invoice or credit note when relevant, list the problem using ONLY the numbers from the facts, and NEVER promise payment."
        )
    else:
        task = (
            "Write a short 2 to 3 line reminder for the approver naming the invoice, vendor, and amount."
        )

    return (
        f"{task}\n\n"
        "Strict rules:\n"
        "1. Use ONLY the facts JSON below. Never invent numbers, amounts, dates, vendor names, or rule violations.\n"
        "2. Do not change, question, or hint at changing the decision.\n"
        "3. Never say an invoice was approved or paid unless decision is AUTO_APPROVE.\n"
        "4. Output plain text only (no Markdown code fences).\n\n"
        f"Facts JSON:\n{facts_json}"
    )


def _generate_with_cache(
    fn_name: str,
    facts: dict[str, Any],
    fallback_fn: Any,
    *,
    require_subject: bool = False,
) -> str:
    """Try cache -> ask_llm -> numeric/safety check -> fallback template without raising."""
    fallback = fallback_fn(facts)
    prompt = _build_prompt(fn_name, facts)
    model_name = _active_model_name()
    key = _cache_key(fn_name, facts, prompt, model_name)

    cached = _load_cached_text(key)
    if cached is not None and _is_valid_ai_text(cached, facts, require_subject=require_subject):
        return cached

    try:
        ai_text = ask_llm(prompt).strip()
    except Exception as exc:
        logger.warning("%s falling back to template: %s", fn_name, type(exc).__name__)
        return fallback

    if not _is_valid_ai_text(ai_text, facts, require_subject=require_subject):
        logger.warning("%s AI response failed safety/numeric validation; using template.", fn_name)
        return fallback

    _save_cached_text(key, ai_text)
    return ai_text


def summarize_case(invoice: dict[str, Any], decision: dict[str, Any]) -> str:
    """Return a 2-3 sentence finance-reviewer summary from invoice and decision facts."""
    try:
        facts = _build_facts(invoice, decision)
        return _generate_with_cache("summarize_case", facts, _template_summarize_case)
    except Exception:
        logger.exception("Unexpected error in summarize_case; returning safe fallback.")
        return "Unable to summarize invoice details safely. Please inspect the invoice record directly."


def draft_vendor_email(invoice: dict[str, Any], decision: dict[str, Any]) -> str:
    """Return a polite vendor email starting with 'Subject: ...', blank line, then body."""
    try:
        facts = _build_facts(invoice, decision)
        if facts.get("decision") == "AUTO_APPROVE":
            return _template_vendor_email(facts)
        return _generate_with_cache(
            "draft_vendor_email",
            facts,
            _template_vendor_email,
            require_subject=True,
        )
    except Exception:
        logger.exception("Unexpected error in draft_vendor_email; returning safe fallback.")
        return (
            "Subject: Invoice Inquiry\n\n"
            "Dear Vendor,\n\n"
            "Please review your recent invoice submission and contact our Accounts Payable team.\n\n"
            "Regards,\nAccounts Payable Team"
        )


def draft_approver_reminder(
    invoice: dict[str, Any],
    decision: dict[str, Any] | None = None,
) -> str:
    """Return a short 2-3 line approver reminder naming invoice, vendor, and amount."""
    try:
        facts = _build_facts(invoice, decision)
        return _generate_with_cache(
            "draft_approver_reminder",
            facts,
            _template_approver_reminder,
        )
    except Exception:
        logger.exception("Unexpected error in draft_approver_reminder; returning safe fallback.")
        return "Reminder: An invoice is pending your review in the Accounts Payable queue."
