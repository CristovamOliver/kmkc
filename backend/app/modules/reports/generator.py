import csv
import io
import re
import zipfile
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.modules.invoices.models import Invoice
from app.shared.storage import LocalFileStorage

STATUS_LABELS = {
    "PAID": "Pago",
    "PENDING": "Pendente",
    "CANCELLED": "Cancelada",
}

OP_LABELS = {
    "INBOUND": "Entrada",
    "OUTBOUND": "Saída",
}

RECEIVABLE_RATE = Decimal("0.05")


def _calculate_receivable(amount: Decimal) -> Decimal:
    return (Decimal(amount) * RECEIVABLE_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _format_document(raw_doc: str | None) -> str:
    if not raw_doc:
        return "—"
    digits = re.sub(r"\D", "", raw_doc)
    if len(digits) == 14:
        return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
    if len(digits) == 11:
        return f"{digits[:3]}.{digits[3:6]}.{digits[6:9]}-{digits[9:]}"
    return raw_doc


def _format_brl(value: Decimal) -> str:
    return f"R$ {Decimal(value):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _format_csv_decimal(value: Decimal) -> str:
    return f"{Decimal(value):.2f}".replace(".", ",")


def _resolve_display_party(inv: Invoice) -> tuple[str, str]:
    party = inv.issuer if inv.operation_type == "INBOUND" else (inv.recipient or inv.issuer)
    name = party.legal_name if party and party.legal_name else "—"
    doc = _format_document(party.document_number if party else None)
    return name, doc


def build_csv_bytes(invoices: list[Invoice]) -> bytes:
    """Generate UTF-8 BOM CSV spreadsheet mirroring the portal table with totals."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Nome / Razão social",
            "CNPJ / CPF",
            "Data de emissão",
            "Valor total (R$)",
            "Valor a receber 5% (R$)",
            "Tipo de operação",
            "Status",
        ]
    )

    total_sum = Decimal("0.00")
    receivable_sum = Decimal("0.00")

    for inv in invoices:
        party_name, party_doc = _resolve_display_party(inv)
        amount = Decimal(inv.total_amount)
        receivable = _calculate_receivable(amount)
        total_sum += amount
        receivable_sum += receivable

        writer.writerow(
            [
                party_name,
                party_doc,
                inv.issue_date.strftime("%d/%m/%Y"),
                _format_csv_decimal(amount),
                _format_csv_decimal(receivable),
                OP_LABELS.get(inv.operation_type, inv.operation_type),
                STATUS_LABELS.get(inv.status, inv.status),
            ]
        )

    writer.writerow(
        [
            "",
            "",
            "TOTAL",
            _format_csv_decimal(total_sum),
            _format_csv_decimal(receivable_sum),
            "",
            "",
        ]
    )
    return buffer.getvalue().encode("utf-8-sig")


def build_zip_bytes(
    invoices: list[Invoice],
    storage: LocalFileStorage,
    include_xml: bool = True,
    include_pdf: bool = True,
    include_csv: bool = True,
) -> bytes:
    """Bundle invoice XML, PDF DANFE, and optional CSV summary into an in-memory ZIP archive."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        if include_csv:
            zf.writestr("resumo_notas_fiscais.csv", build_csv_bytes(invoices))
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
                safe_name = f"{folder}/{inv.fiscal_model}_{inv.invoice_number}_{inv.series}_{file_entity.original_filename}"
                zf.writestr(safe_name, raw)
    return buf.getvalue()


def build_pdf_report_bytes(
    title: str,
    competence_month: date,
    invoices: list[Invoice],
) -> bytes:
    """Generate a formatted landscape PDF fiscal report mirroring the portal table with totals."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        leftMargin=28,
        rightMargin=28,
        topMargin=28,
        bottomMargin=28,
    )
    styles = getSampleStyleSheet()
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=10.5,
    )

    elements = [
        Paragraph(f"<b>KMKC Transportes &amp; Turismo — {escape(title)}</b>", styles["Title"]),
        Paragraph(
            f"Competência: {competence_month.strftime('%m/%Y')} | Total de documentos: {len(invoices)}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    rows: list[list[object]] = [
        [
            "Nome / Razão social",
            "CNPJ / CPF",
            "Data de emissão",
            "Valor total",
            "Valor a receber (5%)",
            "Tipo de operação",
            "Status",
        ]
    ]
    total_sum = Decimal("0.00")
    receivable_sum = Decimal("0.00")

    for inv in invoices:
        party_name, party_doc = _resolve_display_party(inv)
        amount = Decimal(inv.total_amount)
        receivable = _calculate_receivable(amount)
        total_sum += amount
        receivable_sum += receivable

        rows.append(
            [
                Paragraph(escape(party_name), cell_style),
                party_doc,
                inv.issue_date.strftime("%d/%m/%Y"),
                _format_brl(amount),
                _format_brl(receivable),
                OP_LABELS.get(inv.operation_type, inv.operation_type),
                STATUS_LABELS.get(inv.status, inv.status),
            ]
        )

    rows.append(
        [
            "",
            "",
            "TOTAL",
            _format_brl(total_sum),
            _format_brl(receivable_sum),
            "",
            "",
        ]
    )

    col_widths = [245, 110, 78, 95, 102, 82, 73]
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
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C4C6CF")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#EFF4FF")]),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DCE9FF")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (1, 0), (2, -2), "CENTER"),
                ("ALIGN", (2, -1), (2, -1), "RIGHT"),
                ("ALIGN", (3, 0), (4, -1), "RIGHT"),
                ("ALIGN", (5, 0), (6, -1), "CENTER"),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
