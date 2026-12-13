import io
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from xml.etree.ElementTree import Element

from defusedxml import ElementTree as SafeET
from pypdf import PdfReader


@dataclass
class ParsedPartyData:
    """Extracted fiscal party metadata."""

    document_number: str | None = None
    legal_name: str | None = None
    trade_name: str | None = None
    state_registration: str | None = None
    city: str | None = None
    state: str | None = None


@dataclass
class ParsedInvoiceData:
    """Structured metadata extracted from XML (NF-e / NFS-e) or PDF (DANFE)."""

    extraction_status: str = "FAILED"
    fiscal_model: str | None = None
    operation_type: str | None = None
    invoice_number: str | None = None
    series: str | None = None
    access_key: str | None = None
    verification_code: str | None = None
    issue_date: datetime | None = None
    operation_nature: str | None = None
    total_amount: Decimal | None = None
    issuer: ParsedPartyData = field(default_factory=ParsedPartyData)
    recipient: ParsedPartyData = field(default_factory=ParsedPartyData)
    raw_fields: dict[str, Any] = field(default_factory=dict)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _find_first_text(root: Element, names: tuple[str, ...]) -> str | None:
    for elem in root.iter():
        if _strip_ns(elem.tag) in names and elem.text and elem.text.strip():
            return elem.text.strip()
    return None


def _find_child(parent: Element, name: str) -> Element | None:
    for child in parent:
        if _strip_ns(child.tag) == name:
            return child
    return None


def _child_text(parent: Element | None, *names: str) -> str | None:
    if parent is None:
        return None
    for elem in parent.iter():
        if _strip_ns(elem.tag) in names and elem.text and elem.text.strip():
            return elem.text.strip()
    return None


def _parse_iso_datetime(raw: str | None) -> datetime | None:
    if not raw:
        return None
    cleaned = raw.strip()
    try:
        if len(cleaned) == 10:
            return datetime.strptime(cleaned, "%Y-%m-%d").replace(tzinfo=UTC)
        dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _parse_decimal(raw: str | None) -> Decimal | None:
    if not raw:
        return None
    cleaned = raw.strip().replace("R$", "").replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        val = Decimal(cleaned)
        return val if val >= 0 else None
    except InvalidOperation:
        return None


def _digits_only(raw: str | None) -> str:
    return re.sub(r"\D", "", raw or "")


_INVALID_NAME_PREFIXES = (
    "CNPJ",
    "CPF",
    "DATA ",
    "ENDERE",
    "BAIRRO",
    "CEP",
    "MUNIC",
    "INSCRI",
    "FONE",
    "TELEFONE",
    "DANFE",
    "DOCUMENTO AUXILIAR",
    "CHAVE DE ACESSO",
    "PROTOCOLO",
    "NATUREZA",
    "DESTINAT",
    "VALOR ",
    "HORA ",
)


def _clean_party_name(raw: str | None) -> str | None:
    if not raw:
        return None
    cleaned = re.sub(r"\s+", " ", raw).strip(" -:\t\r\n")
    if len(cleaned) < 2 or len(cleaned) > 200:
        return None
    upper = cleaned.upper()
    if any(upper.startswith(prefix) for prefix in _INVALID_NAME_PREFIXES):
        return None
    if re.fullmatch(r"[\d\.\-/\s]+", cleaned):
        return None
    return cleaned


def _extract_pdf_issuer_name(text_content: str) -> str | None:
    # 1. Canhoto padrão DANFE ("RECEBEMOS DE <RAZÃO SOCIAL> OS PRODUTOS...")
    receipt_match = re.search(
        r"RECEBEMOS\s+DE\s+(.{2,180}?)\s+OS\s+PRODUTOS(?:\s+E/OU\s+SERVI[ÇC]OS)?\s+CONSTANTES\s+DA\s+NOTA\s+FISCAL",
        text_content,
        re.IGNORECASE | re.DOTALL,
    )
    if receipt_match:
        name = _clean_party_name(receipt_match.group(1))
        if name:
            return name

    # 2. Quadro "IDENTIFICAÇÃO DO EMITENTE"
    ident_match = re.search(
        r"IDENTIFICA[ÇC][ÃA]O\s+DO\s+EMITENTE\s*[:\-]?\s*\n\s*([^\n]+)",
        text_content,
        re.IGNORECASE,
    )
    if ident_match:
        name = _clean_party_name(ident_match.group(1))
        if name:
            return name

    # 3. Rótulo explícito ("Emitente:" / "Razão Social:")
    explicit_match = re.search(
        r"(?:RAZ[ÃA]O\s+SOCIAL\s+DO\s+EMITENTE|EMITENTE)\s*:\s*([^\n]+)",
        text_content,
        re.IGNORECASE,
    )
    if explicit_match:
        name = _clean_party_name(explicit_match.group(1))
        if name:
            return name

    return None


def _extract_pdf_recipient_document(
    text_content: str, issuer_doc: str | None
) -> str | None:
    """Extract recipient CNPJ or CPF from the DESTINATÁRIO / REMETENTE section."""
    dest_block = re.search(
        r"DESTINAT[ÁA]RIO\s*/?\s*REMETENTE([\s\S]{0,400})",
        text_content,
        re.IGNORECASE,
    )
    if dest_block:
        snippet = dest_block.group(1)
        for pattern in (r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", r"\d{3}\.\d{3}\.\d{3}-\d{2}"):
            for match in re.findall(pattern, snippet):
                digits = _digits_only(match)
                if digits and digits != issuer_doc:
                    return digits

    cnpjs = [_digits_only(c) for c in re.findall(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", text_content)]
    for cnpj in cnpjs:
        if cnpj and cnpj != issuer_doc:
            return cnpj
    return None


def _extract_pdf_recipient_name(text_content: str) -> str | None:
    # 1. Bloco "DESTINATÁRIO / REMETENTE" -> "NOME / RAZÃO SOCIAL" (linha seguinte)
    dest_match = re.search(
        r"DESTINAT[ÁA]RIO\s*/?\s*REMETENTE[\s\S]{0,120}?NOME\s*/?\s*RAZ[ÃA]O\s+SOCIAL\s*[:\-]?\s*\n\s*([^\n]+)",
        text_content,
        re.IGNORECASE,
    )
    if dest_match:
        raw_line = re.split(
            r"\s+(?:CNPJ|CPF|DATA\s+D[AE]\s+EMISS)",
            dest_match.group(1),
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        name = _clean_party_name(raw_line)
        if name:
            return name

    # 2. Fallback no canhoto ("DESTINATÁRIO: <NOME> - <ENDEREÇO>")
    receipt_dest = re.search(
        r"DESTINAT[ÁA]RIO\s*:\s*([^\n\-]{2,160})",
        text_content,
        re.IGNORECASE,
    )
    if receipt_dest:
        name = _clean_party_name(receipt_dest.group(1))
        if name:
            return name

    return None


def _extract_pdf_operation_nature(text_content: str) -> str | None:
    nat_match = re.search(
        r"NATUREZA\s+DA\s+OPERA[ÇC][ÃA]O\s*[:\-]?\s*\n\s*([^\n]+)",
        text_content,
        re.IGNORECASE,
    )
    if nat_match:
        return _clean_party_name(nat_match.group(1))
    return None


def parse_xml_invoice(content: bytes, own_cnpj: str | None = None) -> ParsedInvoiceData:
    """Safely parse Brazilian NF-e or NFS-e XML documents using defusedxml."""
    result = ParsedInvoiceData()
    try:
        root = SafeET.fromstring(content)
    except Exception as exc:
        result.extraction_status = "FAILED"
        result.raw_fields = {"error": str(exc)}
        return result

    # Locate NF-e infNFe node if present
    inf_nfe = None
    for elem in root.iter():
        if _strip_ns(elem.tag) == "infNFe":
            inf_nfe = elem
            break

    if inf_nfe is not None:
        result.fiscal_model = "NFE"
        ide = _find_child(inf_nfe, "ide")
        emit = _find_child(inf_nfe, "emit")
        dest = _find_child(inf_nfe, "dest")
        total = _find_child(inf_nfe, "total")

        raw_id = inf_nfe.attrib.get("Id", "")
        key_digits = _digits_only(raw_id) or _digits_only(_find_first_text(root, ("chNFe",)))
        if len(key_digits) == 44:
            result.access_key = key_digits

        result.invoice_number = _child_text(ide, "nNF")
        result.series = _child_text(ide, "serie") or "1"
        result.operation_nature = _child_text(ide, "natOp")
        result.issue_date = _parse_iso_datetime(_child_text(ide, "dhEmi", "dEmi"))

        if emit is not None:
            result.issuer = ParsedPartyData(
                document_number=_digits_only(_child_text(emit, "CNPJ", "CPF")) or None,
                legal_name=_child_text(emit, "xNome"),
                trade_name=_child_text(emit, "xFant"),
                state_registration=_child_text(emit, "IE"),
                city=_child_text(emit, "xMun"),
                state=_child_text(emit, "UF"),
            )
        if dest is not None:
            result.recipient = ParsedPartyData(
                document_number=_digits_only(_child_text(dest, "CNPJ", "CPF")) or None,
                legal_name=_child_text(dest, "xNome"),
                city=_child_text(dest, "xMun"),
                state=_child_text(dest, "UF"),
            )

        result.total_amount = _parse_decimal(_child_text(total, "vNF"))

        tp_nf = _child_text(ide, "tpNF")
        if own_cnpj and result.issuer.document_number == own_cnpj:
            result.operation_type = "OUTBOUND"
        elif own_cnpj and result.recipient.document_number == own_cnpj:
            result.operation_type = "INBOUND"
        elif tp_nf == "1":
            result.operation_type = "OUTBOUND"
        elif tp_nf == "0":
            result.operation_type = "INBOUND"

    else:
        # Attempt NFS-e extraction (ABRASF / Municipal / Nacional patterns)
        result.fiscal_model = "NFSE"
        result.invoice_number = _find_first_text(root, ("Numero", "nNFSe"))
        result.series = _find_first_text(root, ("Serie",)) or "U"
        result.verification_code = _find_first_text(root, ("CodigoVerificacao", "cVerif"))
        result.issue_date = _parse_iso_datetime(
            _find_first_text(root, ("DataEmissao", "dhEmi", "dCompet"))
        )
        result.operation_nature = _find_first_text(root, ("Discriminacao", "xDescServ"))
        result.total_amount = _parse_decimal(
            _find_first_text(root, ("ValorLiquidoNfse", "ValorServicos", "vServ", "vLiq"))
        )

        prestador = None
        tomador = None
        for elem in root.iter():
            tag = _strip_ns(elem.tag)
            if tag in ("PrestadorServico", "Prestador", "emit") and prestador is None:
                prestador = elem
            elif tag in ("TomadorServico", "Tomador", "toma", "dest") and tomador is None:
                tomador = elem

        if prestador is not None:
            result.issuer = ParsedPartyData(
                document_number=_digits_only(_child_text(prestador, "Cnpj", "CNPJ", "Cpf", "CPF"))
                or None,
                legal_name=_child_text(prestador, "RazaoSocial", "xNome"),
                trade_name=_child_text(prestador, "NomeFantasia", "xFant"),
                city=_child_text(prestador, "xMun"),
                state=_child_text(prestador, "Uf", "UF"),
            )
        if tomador is not None:
            result.recipient = ParsedPartyData(
                document_number=_digits_only(_child_text(tomador, "Cnpj", "CNPJ", "Cpf", "CPF"))
                or None,
                legal_name=_child_text(tomador, "RazaoSocial", "xNome"),
                city=_child_text(tomador, "xMun"),
                state=_child_text(tomador, "Uf", "UF"),
            )
        if own_cnpj and result.issuer.document_number == own_cnpj:
            result.operation_type = "OUTBOUND"
        elif own_cnpj and result.recipient.document_number == own_cnpj:
            result.operation_type = "INBOUND"

    filled = sum(
        bool(v)
        for v in (
            result.invoice_number,
            result.total_amount is not None,
            result.issuer.document_number,
            result.issue_date,
        )
    )
    if filled == 4:
        result.extraction_status = "EXTRACTED"
    elif filled > 0:
        result.extraction_status = "PARTIAL"
    else:
        result.extraction_status = "FAILED"

    result.raw_fields = {
        "fiscal_model": result.fiscal_model,
        "operation_type": result.operation_type,
        "invoice_number": result.invoice_number,
        "series": result.series,
        "access_key": result.access_key,
        "issuer_document": result.issuer.document_number,
        "issuer_name": result.issuer.legal_name,
        "recipient_document": result.recipient.document_number,
        "recipient_name": result.recipient.legal_name,
        "operation_nature": result.operation_nature,
        "total_amount": str(result.total_amount) if result.total_amount is not None else None,
    }
    return result


def parse_pdf_invoice(content: bytes, own_cnpj: str | None = None) -> ParsedInvoiceData:
    """Extract metadata from a PDF DANFE / NFS-e text layer."""
    result = ParsedInvoiceData()
    try:
        reader = PdfReader(io.BytesIO(content))
        text_content = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:
        result.extraction_status = "FAILED"
        result.raw_fields = {"error": str(exc)}
        return result

    if not text_content.strip():
        result.extraction_status = "FAILED"
        result.raw_fields = {"warning": "PDF sem camada de texto legível (possivelmente escaneado)."}
        return result

    # 1. Access key (44 digits, possibly space-grouped)
    key_match = re.search(r"(?:\d[\s.\-]*){44}", text_content)
    if key_match:
        digits = _digits_only(key_match.group(0))
        if len(digits) == 44:
            result.access_key = digits
            result.fiscal_model = "NFE"
            # Standard Brazilian 44-digit NF-e key layout:
            # 0..2 UF, 2..6 AAMM, 6..20 CNPJ, 20..22 Mod(55), 22..25 Serie, 25..34 nNF
            result.issuer.document_number = digits[6:20]
            result.series = str(int(digits[22:25]))
            result.invoice_number = str(int(digits[25:34])).zfill(6)

    if not result.fiscal_model:
        if re.search(r"NFS-?e|Nota\s+Fiscal\s+de\s+Servi", text_content, re.IGNORECASE):
            result.fiscal_model = "NFSE"
        else:
            result.fiscal_model = "NFE"

    # 2. Invoice number fallback
    if not result.invoice_number:
        num_match = re.search(
            r"(?:N[ºo°.]?\s*(?:da\s+Nota)?|NF-?e\s*N[ºo°]?)\s*[:\-]?\s*0*([0-9]{1,9})",
            text_content,
            re.IGNORECASE,
        )
        if num_match:
            result.invoice_number = num_match.group(1)

    # 3. Series fallback
    if not result.series:
        serie_match = re.search(r"S[ÉE]RIE\s*[:\-]?\s*([0-9A-Z]{1,5})", text_content, re.IGNORECASE)
        if serie_match:
            result.series = serie_match.group(1)

    # 4. CNPJs/CPFs and Party Names (Emitente / Destinatário)
    cnpjs = [_digits_only(c) for c in re.findall(r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}", text_content)]
    if cnpjs and not result.issuer.document_number:
        result.issuer.document_number = cnpjs[0]
    result.recipient.document_number = _extract_pdf_recipient_document(
        text_content, result.issuer.document_number
    )

    result.issuer.legal_name = _extract_pdf_issuer_name(text_content)
    result.recipient.legal_name = _extract_pdf_recipient_name(text_content)
    result.operation_nature = _extract_pdf_operation_nature(text_content)

    if own_cnpj:
        if result.issuer.document_number == own_cnpj:
            result.operation_type = "OUTBOUND"
        elif result.recipient.document_number == own_cnpj:
            result.operation_type = "INBOUND"

    # 5. Total amount
    amount_match = re.search(
        r"(?:VALOR\s+TOTAL\s+(?:DA\s+NOTA|DOS\s+SERVI[ÇC]OS)|TOTAL\s+DA\s+NF-?E)\s*[:\-]?\s*(?:R\$\s*)?([0-9\.\,]+)",
        text_content,
        re.IGNORECASE,
    )
    if not amount_match:
        amount_match = re.search(r"R\$\s*([0-9]{1,3}(?:\.[0-9]{3})*,[0-9]{2})", text_content)
    if amount_match:
        result.total_amount = _parse_decimal(amount_match.group(1))

    # 6. Issue date (prioritize explicit "DATA DA EMISSÃO", fallback to first DD/MM/YYYY)
    date_match = re.search(
        r"DATA\s+D[AE]\s+EMISS[ÃA]O[\s\S]{0,60}?(\d{2}/\d{2}/\d{4})",
        text_content,
        re.IGNORECASE,
    ) or re.search(r"(\d{2}/\d{2}/\d{4})", text_content)
    if date_match:
        try:
            result.issue_date = datetime.strptime(date_match.group(1), "%d/%m/%Y").replace(tzinfo=UTC)
        except ValueError:
            pass

    filled = sum(
        bool(v)
        for v in (
            result.invoice_number,
            result.total_amount is not None,
            result.issuer.document_number,
            result.access_key,
        )
    )
    if filled >= 3:
        result.extraction_status = "EXTRACTED"
    elif filled > 0:
        result.extraction_status = "PARTIAL"
    else:
        result.extraction_status = "FAILED"

    result.raw_fields = {
        "fiscal_model": result.fiscal_model,
        "operation_type": result.operation_type,
        "invoice_number": result.invoice_number,
        "series": result.series,
        "access_key": result.access_key,
        "issuer_document": result.issuer.document_number,
        "issuer_name": result.issuer.legal_name,
        "recipient_document": result.recipient.document_number,
        "recipient_name": result.recipient.legal_name,
        "operation_nature": result.operation_nature,
        "total_amount": str(result.total_amount) if result.total_amount is not None else None,
    }
    return result
