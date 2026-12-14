import io
import re
import textwrap
import zipfile
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.drawing.spreadsheet_drawing import AnchorMarker, OneCellAnchor
from openpyxl.drawing.xdr import XDRPositiveSize2D
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils.units import pixels_to_EMU
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.invoices.models import Invoice
from app.shared.storage import LocalFileStorage
from app.shared.utils import (
    BRT,
    DEFAULT_RECEIVABLE_PERCENTAGE,
    calculate_receivable,
    format_brl,
    strip_accents,
)

LOGO_PATH = Path(__file__).resolve().parents[2] / "assets" / "kmkc-logo.png"

STATUS_LABELS = {
    "PAID": "Pago",
    "PENDING": "Pendente",
}

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _sanitize_archive_filename(filename: str) -> str:
    raw = Path(filename or "documento").name
    stem = Path(raw).stem
    suffix = Path(raw).suffix.lower()
    normalized_stem = strip_accents(stem)
    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", normalized_stem).strip("_")[:80] or "documento"
    safe_suffix = re.sub(r"[^a-z0-9.]", "", suffix)[:10]
    return f"{safe_stem}{safe_suffix}"


def _format_inclusion_date(dt: datetime | None) -> str:
    if dt is None:
        return "—"
    aware = dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt
    return aware.astimezone(BRT).strftime("%d/%m/%Y")


def _format_percentage(percentage: Decimal | None = None) -> str:
    pct = Decimal(percentage) if percentage is not None else DEFAULT_RECEIVABLE_PERCENTAGE
    if pct == pct.to_integral_value():
        return f"{int(pct)}%"
    return f"{pct.normalize():f}%".replace(".", ",")


def _sanitize_spreadsheet_cell(value: str) -> str:
    """Neutralize spreadsheet formula injection (DDE/Formula Injection) on text cells."""
    if not value:
        return value
    stripped = value.lstrip(" ")
    if value.startswith(_FORMULA_PREFIXES) or stripped.startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def _resolve_display_party_name(inv: Invoice) -> str:
    party = inv.recipient or inv.issuer
    return party.legal_name if party and party.legal_name else "—"


def _resolve_period_text(competence_month: date | None, period_label: str | None) -> str:
    if period_label:
        return f"Período: {period_label}"
    if competence_month is not None:
        return f"Competência: {competence_month.strftime('%m/%Y')}"
    return "Período: Todo o período"


def build_xlsx_bytes(
    title: str,
    competence_month: date | None,
    invoices: list[Invoice],
    period_label: str | None = None,
    client_subtitle: str | None = None,
) -> bytes:
    """Generate formatted Excel (.xlsx) summary spreadsheet with centered KMKC logo and totals."""
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "Resumo Notas Fiscais"
    ws.views.sheetView[0].showGridLines = False

    col_widths = [
        ("A", 42),
        ("B", 15),
        ("C", 15),
        ("D", 22),
        ("E", 12),
        ("F", 26),
        ("G", 22),
        ("H", 13),
    ]
    for col_letter, width in col_widths:
        ws.column_dimensions[col_letter].width = width

    ws.row_dimensions[1].height = 18
    ws.row_dimensions[2].height = 24
    ws.row_dimensions[3].height = 24
    ws.row_dimensions[4].height = 18
    ws.row_dimensions[5].height = 26
    ws.row_dimensions[6].height = 18
    ws.row_dimensions[7].height = 10

    ws.merge_cells("A1:H4")
    white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
    for row_idx in range(1, 8):
        for col_idx in range(1, 9):
            ws.cell(row=row_idx, column=col_idx).fill = white_fill

    if LOGO_PATH.is_file():
        xl_logo = XLImage(str(LOGO_PATH))
        logo_w = 135
        logo_h = 90
        col_widths_px = [int(w * 7 + 5) for _, w in col_widths]
        total_table_px = sum(col_widths_px)
        center_x = max(0, (total_table_px - logo_w) // 2)

        acc_x = 0
        start_col = 0
        col_off_px = 0
        for idx, px in enumerate(col_widths_px):
            if acc_x + px > center_x:
                start_col = idx
                col_off_px = center_x - acc_x
                break
            acc_x += px

        marker = AnchorMarker(
            col=start_col,
            colOff=pixels_to_EMU(col_off_px),
            row=0,
            rowOff=pixels_to_EMU(10),
        )
        size = XDRPositiveSize2D(cx=pixels_to_EMU(logo_w), cy=pixels_to_EMU(logo_h))
        xl_logo.anchor = OneCellAnchor(_from=marker, ext=size)
        ws.add_image(xl_logo)

    ws.merge_cells("A5:H5")
    title_cell = ws["A5"]
    title_cell.value = f"KMKC Transportes & Turismo — {title}"
    title_cell.font = Font(name="Calibri", size=14, bold=True, color="022448")
    title_cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("A6:H6")
    subtitle_cell = ws["A6"]
    period_text = _resolve_period_text(competence_month, period_label)
    subtitle_parts = [
        part
        for part in (client_subtitle, period_text, f"Total de documentos: {len(invoices)}")
        if part
    ]
    subtitle_cell.value = " | ".join(subtitle_parts)
    subtitle_cell.font = Font(name="Calibri", size=10, color="475569")
    subtitle_cell.alignment = Alignment(horizontal="center", vertical="center")

    headers = [
        "Nome / Razão social",
        "Data de emissão",
        "Data de inclusão",
        "Valor total (R$)",
        "Comissão",
        "Valor pago com comissão (R$)",
        "Valor pendente (R$)",
        "Status",
    ]

    thin_side = Side(style="thin", color="C4C6CF")
    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_fill = PatternFill(start_color="022448", end_color="022448", fill_type="solid")
    zebra_fill = PatternFill(start_color="EFF4FF", end_color="EFF4FF", fill_type="solid")
    total_fill = PatternFill(start_color="DCE9FF", end_color="DCE9FF", fill_type="solid")
    currency_fmt = '"R$" #,##0.00;-"R$" #,##0.00'
    total_currency_fmt = '"Total: R$" #,##0.00;-"Total: R$" #,##0.00'

    header_row = 8
    ws.row_dimensions[header_row].height = 26
    for col_idx, label in enumerate(headers, start=1):
        cell = ws.cell(row=header_row, column=col_idx, value=label)
        cell.font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
        cell.fill = header_fill
        cell.border = cell_border
        if col_idx == 1:
            cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
        elif col_idx in (4, 6, 7):
            cell.alignment = Alignment(horizontal="right", vertical="center", wrap_text=True)
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

    first_data_row = header_row + 1
    total_sum = Decimal("0.00")
    paid_commission_sum = Decimal("0.00")
    pending_commission_sum = Decimal("0.00")

    for offset, inv in enumerate(invoices):
        row_num = first_data_row + offset
        party_name = _resolve_display_party_name(inv)
        wrapped_lines = max(1, len(textwrap.wrap(party_name, width=36)))
        ws.row_dimensions[row_num].height = max(22, wrapped_lines * 16 + 8)
        amount = Decimal(inv.total_amount)
        commission_val = calculate_receivable(amount, inv.receivable_percentage)
        paid_val = commission_val if inv.status == "PAID" else Decimal("0.00")
        pending_val = commission_val if inv.status == "PENDING" else Decimal("0.00")
        total_sum += amount
        paid_commission_sum += paid_val
        pending_commission_sum += pending_val

        values = [
            _sanitize_spreadsheet_cell(party_name),
            inv.issue_date.strftime("%d/%m/%Y"),
            _format_inclusion_date(inv.created_at),
            float(amount),
            _format_percentage(inv.receivable_percentage),
            float(paid_val),
            float(pending_val),
            _sanitize_spreadsheet_cell(STATUS_LABELS.get(inv.status, inv.status)),
        ]
        is_zebra = offset % 2 == 1
        for col_idx, val in enumerate(values, start=1):
            cell = ws.cell(row=row_num, column=col_idx, value=val)
            cell.font = Font(name="Calibri", size=10, color="0F172A")
            cell.border = cell_border
            if is_zebra:
                cell.fill = zebra_fill
            if col_idx == 1:
                cell.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
            elif col_idx in (4, 6, 7):
                cell.alignment = Alignment(horizontal="right", vertical="center")
                cell.number_format = currency_fmt
            else:
                cell.alignment = Alignment(horizontal="center", vertical="center")

    total_row = first_data_row + len(invoices)
    ws.row_dimensions[total_row].height = 24
    last_data_row = total_row - 1
    total_formula = f"=SUM(D{first_data_row}:D{last_data_row})" if invoices else float(total_sum)
    paid_formula = (
        f"=SUM(F{first_data_row}:F{last_data_row})" if invoices else float(paid_commission_sum)
    )
    pending_formula = (
        f"=SUM(G{first_data_row}:G{last_data_row})" if invoices else float(pending_commission_sum)
    )

    total_values = ["", "", "", total_formula, "", paid_formula, pending_formula, ""]
    for col_idx, val in enumerate(total_values, start=1):
        cell = ws.cell(row=total_row, column=col_idx, value=val)
        cell.font = Font(name="Calibri", size=10, bold=True, color="022448")
        cell.fill = total_fill
        cell.border = cell_border
        if col_idx in (4, 6, 7):
            cell.alignment = Alignment(horizontal="right", vertical="center")
            cell.number_format = total_currency_fmt
        else:
            cell.alignment = Alignment(horizontal="center", vertical="center")

    ws.page_setup.orientation = ws.ORIENTATION_LANDSCAPE
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_zip_bytes(
    invoices: list[Invoice],
    storage: LocalFileStorage,
    title: str = "Pacote Contábil",
    competence_month: date | None = None,
    include_xml: bool = True,
    include_pdf: bool = True,
    include_xlsx: bool = False,
    include_summary_pdf: bool = False,
    period_label: str | None = None,
    client_subtitle: str | None = None,
) -> bytes:
    """Bundle selected XML, DANFE PDF, Excel summary, and PDF summary into a ZIP archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        if include_xlsx:
            zf.writestr(
                "resumo_notas_fiscais.xlsx",
                build_xlsx_bytes(
                    title,
                    competence_month,
                    invoices,
                    period_label=period_label,
                    client_subtitle=client_subtitle,
                ),
            )
        if include_summary_pdf:
            zf.writestr(
                "resumo_notas_fiscais.pdf",
                build_pdf_report_bytes(
                    title,
                    competence_month,
                    invoices,
                    period_label=period_label,
                    client_subtitle=client_subtitle,
                ),
            )
        for inv in invoices:
            for file_entity in inv.files:
                if file_entity.file_type == "XML" and not include_xml:
                    continue
                if file_entity.file_type == "PDF" and not include_pdf:
                    continue
                try:
                    raw = storage.read_bytes(file_entity.storage_path)
                except Exception:
                    continue
                folder = file_entity.file_type.lower()
                clean_orig = _sanitize_archive_filename(file_entity.original_filename)
                safe_name = f"{folder}/{inv.fiscal_model}_{inv.invoice_number}_{inv.series}_{clean_orig}"
                zf.writestr(safe_name, raw)
    return buf.getvalue()


def build_pdf_report_bytes(
    title: str,
    competence_month: date | None,
    invoices: list[Invoice],
    period_label: str | None = None,
    client_subtitle: str | None = None,
) -> bytes:
    """Generate a formatted landscape PDF fiscal report with centered KMKC logo and totals."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=24,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontName="Helvetica-Bold",
        fontSize=15,
        leading=18,
        textColor=colors.HexColor("#022448"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        alignment=TA_CENTER,
        fontName="Helvetica",
        fontSize=9.5,
        leading=12,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=10.5,
    )

    elements: list[object] = []
    if LOGO_PATH.is_file():
        logo = RLImage(str(LOGO_PATH), width=114, height=76)
        logo.hAlign = "CENTER"
        elements.append(logo)
        elements.append(Spacer(1, 6))

    period_text = _resolve_period_text(competence_month, period_label)
    subtitle_parts = [
        part
        for part in (client_subtitle, period_text, f"Total de documentos: {len(invoices)}")
        if part
    ]

    elements.extend(
        [
            Paragraph(f"<b>KMKC Transportes &amp; Turismo — {escape(title)}</b>", title_style),
            Paragraph(
                escape(" | ".join(subtitle_parts)),
                subtitle_style,
            ),
            Spacer(1, 4),
        ]
    )

    header_style_left = ParagraphStyle(
        "TableHeaderLeft",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=8.5,
        leading=10.5,
        textColor=colors.white,
        alignment=TA_LEFT,
    )
    header_style_center = ParagraphStyle(
        "TableHeaderCenter",
        parent=header_style_left,
        alignment=TA_CENTER,
    )
    header_style_right = ParagraphStyle(
        "TableHeaderRight",
        parent=header_style_left,
        alignment=TA_RIGHT,
    )

    rows: list[list[object]] = [
        [
            Paragraph("Nome / Razão social", header_style_left),
            Paragraph("Data de emissão", header_style_center),
            Paragraph("Data de inclusão", header_style_center),
            Paragraph("Valor total", header_style_right),
            Paragraph("Comissão", header_style_center),
            Paragraph("Valor pago com comissão", header_style_right),
            Paragraph("Valor pendente", header_style_right),
            Paragraph("Status", header_style_center),
        ]
    ]
    total_sum = Decimal("0.00")
    paid_commission_sum = Decimal("0.00")
    pending_commission_sum = Decimal("0.00")

    for inv in invoices:
        party_name = _resolve_display_party_name(inv)
        amount = Decimal(inv.total_amount)
        commission_val = calculate_receivable(amount, inv.receivable_percentage)
        paid_val = commission_val if inv.status == "PAID" else Decimal("0.00")
        pending_val = commission_val if inv.status == "PENDING" else Decimal("0.00")
        total_sum += amount
        paid_commission_sum += paid_val
        pending_commission_sum += pending_val

        rows.append(
            [
                Paragraph(escape(party_name), cell_style),
                inv.issue_date.strftime("%d/%m/%Y"),
                _format_inclusion_date(inv.created_at),
                format_brl(amount),
                _format_percentage(inv.receivable_percentage),
                format_brl(paid_val),
                format_brl(pending_val),
                STATUS_LABELS.get(inv.status, inv.status),
            ]
        )

    rows.append(
        [
            "",
            "",
            "",
            f"Total: {format_brl(total_sum)}",
            "",
            f"Total: {format_brl(paid_commission_sum)}",
            f"Total: {format_brl(pending_commission_sum)}",
            "",
        ]
    )

    col_widths = [196, 68, 68, 106, 56, 125, 106, 60]
    table = Table(rows, colWidths=col_widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#022448")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C4C6CF")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#EFF4FF")]),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DCE9FF")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 0), (2, -2), "CENTER"),
                ("ALIGN", (3, 0), (3, -1), "RIGHT"),
                ("ALIGN", (4, 0), (4, -1), "CENTER"),
                ("ALIGN", (5, 0), (6, -1), "RIGHT"),
                ("ALIGN", (7, 0), (7, -1), "CENTER"),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
