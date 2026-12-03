"""PDF text extraction with Tesseract OCR fallback for scanned invoices.

Known limitation: OCR confidence scoring uses binary source grounding
(1.0 when grounded in extracted text, 0.0 when ungrounded) rather than
per-character Tesseract OCR confidence scores, and does not emit
OCR-specific extraction warnings.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image
import pymupdf

try:
    import pytesseract
except ImportError:  # pragma: no cover - handled gracefully if not installed
    pytesseract = None

logger = logging.getLogger(__name__)

MIN_TEXT_CHARS = 50
OCR_DPI = 200


def _has_pdf_header(pdf_path: Path) -> bool:
    """Return True if the file begins with a PDF signature within the first 1024 bytes."""
    try:
        with pdf_path.open("rb") as handle:
            return b"%PDF-" in handle.read(1024)
    except OSError:
        return False


def _count_non_whitespace(text: str) -> int:
    """Return the number of non-whitespace characters in text."""
    return len("".join(text.split()))


def _extract_embedded_text(doc: pymupdf.Document) -> str:
    """Extract embedded text from all pages of an open PDF document."""
    page_texts: list[str] = []
    for page in doc:
        text = page.get_text("text")
        if text and text.strip():
            page_texts.append(text.strip())
    return "\n".join(page_texts)


def _ocr_page(page: pymupdf.Page, dpi: int) -> str:
    """Render one PDF page to an RGB image at the given DPI and run OCR."""
    if pytesseract is None:
        return ""

    pixmap = page.get_pixmap(dpi=dpi, alpha=False)
    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    try:
        text = pytesseract.image_to_string(image)
    finally:
        image.close()
    return text.strip()


def _extract_ocr_text(doc: pymupdf.Document, dpi: int = OCR_DPI) -> str:
    """Run Tesseract OCR across all pages of an open PDF document."""
    if pytesseract is None:
        logger.warning("pytesseract is not installed; skipping OCR fallback.")
        return ""

    ocr_errors: tuple[type[Exception], ...] = (OSError, RuntimeError, ValueError)
    tesseract_error = getattr(pytesseract, "TesseractError", None)
    if isinstance(tesseract_error, type) and issubclass(tesseract_error, Exception):
        ocr_errors = (*ocr_errors, tesseract_error)

    page_texts: list[str] = []
    for page_index, page in enumerate(doc, start=1):
        try:
            text = _ocr_page(page, dpi)
        except ocr_errors as exc:
            logger.warning("OCR failed on page %d: %s", page_index, exc)
            continue

        if text:
            page_texts.append(text)

    return "\n".join(page_texts)


def read_pdf_text(path: str) -> str:
    """Read text from a PDF, falling back to 200 DPI OCR for scanned pages.

    Returns an empty string if the file is missing, unreadable, encrypted,
    or if both embedded text extraction and OCR fail.
    """
    if not isinstance(path, str) or not path.strip():
        logger.warning("Invalid PDF path provided.")
        return ""

    pdf_path = Path(path)
    if not pdf_path.is_file():
        logger.warning("PDF file not found: %s", pdf_path.name)
        return ""

    if not _has_pdf_header(pdf_path):
        logger.warning("File is not a valid PDF: %s", pdf_path.name)
        return ""

    try:
        with pymupdf.open(pdf_path) as doc:
            if not doc.is_pdf:
                logger.warning("Document is not a valid PDF: %s", pdf_path.name)
                return ""

            if doc.needs_pass:
                logger.warning("PDF is password-protected: %s", pdf_path.name)
                return ""

            embedded_text = _extract_embedded_text(doc)
            if _count_non_whitespace(embedded_text) >= MIN_TEXT_CHARS:
                return embedded_text

            ocr_text = _extract_ocr_text(doc, dpi=OCR_DPI)
            return ocr_text or embedded_text
    except (pymupdf.EmptyFileError, pymupdf.FileDataError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Failed to read PDF %s: %s", pdf_path.name, exc)
        return ""
