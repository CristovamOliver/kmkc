import csv
import io
import zipfile
from datetime import date
from decimal import Decimal

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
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


def build_csv_bytes(invoices: list[Invoice]) -> bytes:
    """Generate UTF-8 BOM CSV spreadsheet for accounting import."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(
        [
            "Emissão",
            "Competência",
            "Modelo",
            "Operação",
            "Número",
            "Série",
            "Status",
            "Chave de Acesso",
            "CNPJ/CPF Emitente",
            "Emitente",
            "CNPJ/CPF Destinatário",
            "Destinatário",
            "Natureza da Operação",
            "Valor Total (BRL)",
        ]
    )
    for inv in invoices:
        writer.writerow(
            [
                inv.issue_date.strftime("%d/%m/%Y %H:%M"),
                inv.competence_month.strftime("%m/%Y"),
                inv.fiscal_model,
                OP_LABELS.get(inv.operation_type, inv.operation_type),
                inv.invoice_number,
                inv.series,
                STATUS_LABELS.get(inv.status, inv.status),
                inv.access_key or "",
                inv.issuer.document_number,
                inv.issuer.legal_name,
                inv.recipient.document_number if inv.recipient else "",
                inv.recipient.legal_name if inv.recipient else "",
                inv.operation_nature or "",
                f"{Decimal(inv.total_amount):.2f}".replace(".", ","),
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
    """Generate a formatted landscape PDF fiscal audit report."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=28, bottomMargin=28)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>KMKC Transportes &amp; Turismo — {title}</b>", styles["Title"]),
        Paragraph(
            f"Competência: {competence_month.strftime('%m/%Y')} | Total de documentos: {len(invoices)}",
            styles["Normal"],
        ),
        Spacer(1, 14),
    ]

    rows = [["Emissão", "Modelo/Número", "Emitente", "CNPJ Emitente", "Tipo", "Status", "Valor (R$)"]]
    total_sum = Decimal("0.00")
    for inv in invoices:
        total_sum += Decimal(inv.total_amount)
        rows.append(
            [
                inv.issue_date.strftime("%d/%m/%Y"),
                f"{inv.fiscal_model} {inv.invoice_number}/{inv.series}",
                inv.issuer.legal_name[:34],
                inv.issuer.document_number,
                OP_LABELS.get(inv.operation_type, inv.operation_type),
                STATUS_LABELS.get(inv.status, inv.status),
                f"R$ {Decimal(inv.total_amount):,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
            ]
        )
    rows.append(
        [
            "",
            "",
            "",
            "",
            "",
            "TOTAL",
            f"R$ {total_sum:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        ]
    )

    table = Table(rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#022448")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C4C6CF")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#EFF4FF")]),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#DCE9FF")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buf.getvalue()
