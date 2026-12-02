"""ReportLab invoice PDF renderers with three visually distinct layouts."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


def _draw_table(
    c: canvas.Canvas,
    x: float,
    y_top: float,
    col_widths: list[float],
    headers: list[str],
    rows: list[list[str]],
    header_bg: colors.Color,
    header_fg: colors.Color,
    zebra: bool = False,
) -> float:
    """Draw a clean bordered line-item table and return the bottom Y coordinate."""
    row_height = 7 * mm
    total_w = sum(col_widths)

    # Header
    c.setFillColor(header_bg)
    c.rect(x, y_top - row_height, total_w, row_height, fill=1, stroke=1)
    c.setFillColor(header_fg)
    c.setFont("Helvetica-Bold", 8.5)
    cursor_x = x
    for idx, heading in enumerate(headers):
        if idx >= 1:
            c.drawRightString(cursor_x + col_widths[idx] - 2 * mm, y_top - 4.8 * mm, heading)
        else:
            c.drawString(cursor_x + 2 * mm, y_top - 4.8 * mm, heading)
        cursor_x += col_widths[idx]

    current_y = y_top - row_height
    c.setFont("Helvetica", 8.5)
    for row_idx, row in enumerate(rows):
        if zebra and row_idx % 2 == 1:
            c.setFillColor(colors.HexColor("#F4F6F9"))
            c.rect(x, current_y - row_height, total_w, row_height, fill=1, stroke=1)
        else:
            c.setFillColor(colors.white)
            c.rect(x, current_y - row_height, total_w, row_height, fill=1, stroke=1)

        c.setFillColor(colors.black)
        cursor_x = x
        for idx, cell in enumerate(row):
            if idx >= 1:
                c.drawRightString(
                    cursor_x + col_widths[idx] - 2 * mm,
                    current_y - 4.8 * mm,
                    cell,
                )
            else:
                c.drawString(cursor_x + 2 * mm, current_y - 4.8 * mm, cell[:48])
            cursor_x += col_widths[idx]
        current_y -= row_height

    return current_y


def _line_rows(data: dict[str, Any]) -> list[list[str]]:
    """Format invoice line items into table cell strings."""
    rows: list[list[str]] = []
    for item in data["line_items"]:
        rows.append(
            [
                str(item["description"]),
                str(item["quantity"]),
                f"INR {item['unit_price']}",
                f"{item['tax_rate']}%",
                f"INR {item['line_total']}",
            ]
        )
    return rows


def _render_layout_1(c: canvas.Canvas, data: dict[str, Any]) -> None:
    """Layout 1: Corporate navy banner with classic grid table and right-aligned totals."""
    width, height = A4
    margin = 18 * mm

    # Banner
    c.setFillColor(colors.HexColor("#1B365D"))
    c.rect(margin, height - 38 * mm, width - 2 * margin, 22 * mm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(margin + 6 * mm, height - 25 * mm, str(data["vendor_name"]))
    c.setFont("Helvetica", 9.5)
    c.drawString(margin + 6 * mm, height - 31 * mm, f"GSTIN: {data['vendor_gstin']}")
    c.setFont("Helvetica-Bold", 13)
    c.drawRightString(width - margin - 6 * mm, height - 26 * mm, "TAX INVOICE")

    # Metadata block
    y = height - 48 * mm
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 9.5)
    c.drawString(margin, y, "Bill To: Demo Synthetic Enterprises Pvt Ltd (Test)")
    c.setFont("Helvetica", 9)
    c.drawString(margin, y - 5 * mm, f"Currency: {data['currency']}")
    c.drawString(margin, y - 10 * mm, f"Bank Account (Last 4): XXXX XXXX {data['bank_account_last4']}")

    meta_x = width - margin - 72 * mm
    c.setFont("Helvetica", 9.5)
    c.drawString(meta_x, y, f"Invoice No: {data['invoice_number']}")
    c.drawString(meta_x, y - 5 * mm, f"Invoice Date: {data['invoice_date']}")
    c.drawString(meta_x, y - 10 * mm, f"Due Date: {data['due_date']}")
    po_text = data["po_number"] if data["po_number"] else "N/A (Not Printed)"
    if data["po_number"]:
        c.drawString(meta_x, y - 15 * mm, f"PO Number: {po_text}")
    else:
        c.drawString(meta_x, y - 15 * mm, "PO Ref: Not Available")

    # Line items table
    col_widths = [68 * mm, 20 * mm, 30 * mm, 22 * mm, 34 * mm]
    headers = ["Description", "Qty", "Unit Price", "GST %", "Line Total"]
    bottom_y = _draw_table(
        c,
        margin,
        y - 25 * mm,
        col_widths,
        headers,
        _line_rows(data),
        colors.HexColor("#2C4D75"),
        colors.white,
        zebra=False,
    )

    # Totals box
    totals_y = bottom_y - 10 * mm
    c.setFont("Helvetica", 10)
    c.drawRightString(width - margin - 38 * mm, totals_y, "Subtotal:")
    c.drawRightString(width - margin, totals_y, f"INR {data['subtotal']}")
    c.drawRightString(width - margin - 38 * mm, totals_y - 6 * mm, "Tax Amount (GST):")
    c.drawRightString(width - margin, totals_y - 6 * mm, f"INR {data['tax_amount']}")
    c.setFont("Helvetica-Bold", 11)
    c.drawRightString(width - margin - 38 * mm, totals_y - 13 * mm, "Grand Total:")
    c.drawRightString(width - margin, totals_y - 13 * mm, f"INR {data['total']}")

    # Footer
    c.setFont("Helvetica-Oblique", 8)
    c.setFillColor(colors.HexColor("#555555"))
    c.drawString(margin, 20 * mm, f"Synthetic Demo Document | ID: {data['invoice_id']} | Fictional Data Only")


def _render_layout_2(c: canvas.Canvas, data: dict[str, Any]) -> None:
    """Layout 2: Minimal modern left-accent bar with side-by-side panels and zebra table."""
    width, height = A4
    margin = 18 * mm

    # Left accent stripe
    c.setFillColor(colors.HexColor("#0F766E"))
    c.rect(margin, height - 42 * mm, 3 * mm, 24 * mm, fill=1, stroke=0)

    c.setFillColor(colors.HexColor("#0F172A"))
    c.setFont("Helvetica-Bold", 16)
    c.drawString(margin + 7 * mm, height - 24 * mm, str(data["vendor_name"]))
    c.setFont("Helvetica", 9.5)
    c.drawString(margin + 7 * mm, height - 30 * mm, f"Supplier GSTIN: {data['vendor_gstin']}")
    c.drawString(margin + 7 * mm, height - 36 * mm, f"Remit Bank Ending: {data['bank_account_last4']}")

    # Right summary card
    box_x = width - margin - 68 * mm
    c.setStrokeColor(colors.HexColor("#CBD5E1"))
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(box_x, height - 46 * mm, 68 * mm, 28 * mm, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#0F766E"))
    c.setFont("Helvetica-Bold", 11)
    c.drawString(box_x + 4 * mm, height - 23 * mm, "SUPPLIER INVOICE")
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 9)
    c.drawString(box_x + 4 * mm, height - 29 * mm, f"Invoice #: {data['invoice_number']}")
    c.drawString(box_x + 4 * mm, height - 34 * mm, f"Dated: {data['invoice_date']}")
    c.drawString(box_x + 4 * mm, height - 39 * mm, f"Payment Due: {data['due_date']}")
    if data["po_number"]:
        c.drawString(box_x + 4 * mm, height - 44 * mm, f"PO Ref: {data['po_number']}")

    col_widths = [68 * mm, 20 * mm, 30 * mm, 22 * mm, 34 * mm]
    headers = ["Item Description", "Qty", "Rate", "Tax", "Amount"]
    bottom_y = _draw_table(
        c,
        margin,
        height - 56 * mm,
        col_widths,
        headers,
        _line_rows(data),
        colors.HexColor("#0F766E"),
        colors.white,
        zebra=True,
    )

    totals_y = bottom_y - 12 * mm
    c.setFillColor(colors.HexColor("#F8FAFC"))
    c.rect(width - margin - 76 * mm, totals_y - 18 * mm, 76 * mm, 24 * mm, fill=1, stroke=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 9.5)
    c.drawString(width - margin - 72 * mm, totals_y, "Subtotal")
    c.drawRightString(width - margin - 4 * mm, totals_y, f"INR {data['subtotal']}")
    c.drawString(width - margin - 72 * mm, totals_y - 6 * mm, "Total GST")
    c.drawRightString(width - margin - 4 * mm, totals_y - 6 * mm, f"INR {data['tax_amount']}")
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString(width - margin - 72 * mm, totals_y - 13 * mm, "Total Payable")
    c.drawRightString(width - margin - 4 * mm, totals_y - 13 * mm, f"INR {data['total']}")

    c.setFont("Helvetica", 8)
    c.setFillColor(colors.HexColor("#64748B"))
    c.drawString(
        margin,
        20 * mm,
        f"Reference {data['invoice_id']} | Currency: {data['currency']} | Synthetic AP Demo",
    )


def _render_layout_3(c: canvas.Canvas, data: dict[str, Any]) -> None:
    """Layout 3: Compact boxed GST tax-invoice form."""
    width, height = A4
    margin = 16 * mm
    inner_w = width - 2 * margin

    # Outer frame
    c.setStrokeColor(colors.black)
    c.rect(margin, 20 * mm, inner_w, height - 36 * mm, fill=0, stroke=1)

    # Top title bar
    c.setFillColor(colors.HexColor("#E2E8F0"))
    c.rect(margin, height - 28 * mm, inner_w, 12 * mm, fill=1, stroke=1)
    c.setFillColor(colors.black)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(width / 2, height - 23.5 * mm, "TAX INVOICE (SYNTHETIC TEST FORM)")

    # Split info box
    mid_x = margin + inner_w * 0.52
    box_bottom = height - 60 * mm
    c.line(mid_x, height - 28 * mm, mid_x, box_bottom)
    c.line(margin, box_bottom, margin + inner_w, box_bottom)

    c.setFont("Helvetica-Bold", 10)
    c.drawString(margin + 3 * mm, height - 34 * mm, str(data["vendor_name"]))
    c.setFont("Helvetica", 9)
    c.drawString(margin + 3 * mm, height - 40 * mm, f"GSTIN: {data['vendor_gstin']}")
    c.drawString(margin + 3 * mm, height - 46 * mm, f"Bank Last4: {data['bank_account_last4']}")
    c.drawString(margin + 3 * mm, height - 52 * mm, f"Currency: {data['currency']}")

    c.setFont("Helvetica", 9)
    c.drawString(mid_x + 3 * mm, height - 34 * mm, f"Invoice Number: {data['invoice_number']}")
    c.drawString(mid_x + 3 * mm, height - 40 * mm, f"Invoice Date: {data['invoice_date']}")
    c.drawString(mid_x + 3 * mm, height - 46 * mm, f"Due Date: {data['due_date']}")
    if data["po_number"]:
        c.drawString(mid_x + 3 * mm, height - 52 * mm, f"Purchase Order: {data['po_number']}")
    else:
        c.drawString(mid_x + 3 * mm, height - 52 * mm, "Purchase Order: None")

    col_widths = [72 * mm, 20 * mm, 30 * mm, 22 * mm, 34 * mm]
    headers = ["Particulars", "Qty", "Unit Price", "GST", "Total"]
    bottom_y = _draw_table(
        c,
        margin,
        box_bottom - 4 * mm,
        col_widths,
        headers,
        _line_rows(data),
        colors.HexColor("#334155"),
        colors.white,
        zebra=False,
    )

    summary_y = bottom_y - 10 * mm
    c.setFont("Helvetica", 9.5)
    c.drawString(margin + 4 * mm, summary_y, "Declaration: Synthetic test invoice for AP verification.")
    c.drawRightString(width - margin - 40 * mm, summary_y, "Taxable Subtotal:")
    c.drawRightString(width - margin - 4 * mm, summary_y, f"INR {data['subtotal']}")
    c.drawRightString(width - margin - 40 * mm, summary_y - 6 * mm, "GST Total:")
    c.drawRightString(width - margin - 4 * mm, summary_y - 6 * mm, f"INR {data['tax_amount']}")
    c.setFont("Helvetica-Bold", 10.5)
    c.drawRightString(width - margin - 40 * mm, summary_y - 13 * mm, "Invoice Total:")
    c.drawRightString(width - margin - 4 * mm, summary_y - 13 * mm, f"INR {data['total']}")

    c.setFont("Helvetica", 8)
    c.drawString(margin + 3 * mm, 24 * mm, f"Internal ID: {data['invoice_id']}")


def render_invoice(data: dict[str, Any], output_path: Path, layout: int = 1) -> Path:
    """Render a synthetic invoice dictionary into a readable ReportLab PDF.

    Args:
        data: Invoice extraction-shaped dictionary conforming to docs/DATA_CONTRACTS.md.
        output_path: Destination PDF path.
        layout: Visual template selector (1, 2, or 3).

    Returns:
        The written PDF path.
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(output_path), pagesize=A4)
    c.setTitle(f"Synthetic Invoice {data['invoice_number']}")

    if layout == 1:
        _render_layout_1(c, data)
    elif layout == 2:
        _render_layout_2(c, data)
    elif layout == 3:
        _render_layout_3(c, data)
    else:
        raise ValueError(f"Unsupported invoice layout '{layout}'. Expected 1, 2, or 3.")

    c.showPage()
    c.save()
    return output_path
