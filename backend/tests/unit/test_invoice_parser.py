import io
from decimal import Decimal

from reportlab.pdfgen import canvas

from app.modules.invoices.parser import parse_pdf_invoice, parse_xml_invoice

SAMPLE_NFE_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe" versao="4.00">
  <NFe>
    <infNFe Id="NFe35261212345678000190550010000041281029384756" versao="4.00">
      <ide>
        <natOp>Compra para manutencao de frota</natOp>
        <serie>1</serie>
        <nNF>4128</nNF>
        <dhEmi>2026-12-04T14:22:00-03:00</dhEmi>
        <tpNF>1</tpNF>
      </ide>
      <emit>
        <CNPJ>12345678000190</CNPJ>
        <xNome>Auto Pecas Meridional Ltda</xNome>
        <enderEmit><xMun>Sao Paulo</xMun><UF>SP</UF></enderEmit>
      </emit>
      <dest>
        <CNPJ>09876543000121</CNPJ>
        <xNome>KMKC Transportes &amp; Turismo Ltda</xNome>
        <enderDest><xMun>Curitiba</xMun><UF>PR</UF></enderDest>
      </dest>
      <total>
        <ICMSTot><vNF>3480.00</vNF></ICMSTot>
      </total>
    </infNFe>
  </NFe>
</nfeProc>
"""


def _build_danfe_pdf_bytes() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(
        40,
        800,
        "RECEBEMOS DE AUTO PECAS MERIDIONAL LTDA OS PRODUTOS CONSTANTES DA NOTA FISCAL INDICADA AO LADO",
    )
    c.drawString(40, 780, "DANFE - Documento Auxiliar da Nota Fiscal Eletronica")
    c.drawString(40, 760, "CHAVE DE ACESSO: 3526 1212 3456 7800 0190 5500 1000 0041 2810 2938 4756")
    c.drawString(40, 740, "NATUREZA DA OPERACAO")
    c.drawString(40, 725, "Venda de Mercadoria")
    c.drawString(40, 710, "Emitente CNPJ: 12.345.678/0001-90")
    c.drawString(40, 695, "DESTINATARIO / REMETENTE")
    c.drawString(40, 680, "NOME / RAZAO SOCIAL")
    c.drawString(40, 665, "KMKC TRANSPORTES & TURISMO LTDA")
    c.drawString(40, 650, "Destinatario CNPJ: 09.876.543/0001-21")
    c.drawString(40, 635, "DATA DA EMISSAO")
    c.drawString(40, 620, "04/12/2026")
    c.drawString(40, 600, "VALOR TOTAL DA NOTA: R$ 3.480,00")
    c.save()
    return buf.getvalue()


def test_parse_nfe_xml_extracts_all_fields() -> None:
    parsed = parse_xml_invoice(SAMPLE_NFE_XML, own_cnpj="09876543000121")
    assert parsed.extraction_status == "EXTRACTED"
    assert parsed.fiscal_model == "NFE"
    assert parsed.operation_type == "INBOUND"
    assert parsed.invoice_number == "4128"
    assert parsed.series == "1"
    assert parsed.access_key == "35261212345678000190550010000041281029384756"
    assert parsed.issuer.document_number == "12345678000190"
    assert parsed.recipient.document_number == "09876543000121"
    assert parsed.total_amount == Decimal("3480.00")


def test_parse_xml_blocks_xxe_attack() -> None:
    malicious = b"""<?xml version="1.0"?>
    <!DOCTYPE foo [ <!ENTITY xxe SYSTEM "file:///etc/passwd"> ]>
    <NFe><infNFe><ide><nNF>&xxe;</nNF></ide></infNFe></NFe>
    """
    parsed = parse_xml_invoice(malicious)
    assert parsed.extraction_status == "FAILED"


def test_parse_pdf_danfe_extracts_key_cnpj_and_amount() -> None:
    pdf_bytes = _build_danfe_pdf_bytes()
    parsed = parse_pdf_invoice(pdf_bytes, own_cnpj="09876543000121")
    assert parsed.extraction_status == "EXTRACTED"
    assert parsed.fiscal_model == "NFE"
    assert parsed.operation_type == "INBOUND"
    assert parsed.access_key == "35261212345678000190550010000041281029384756"
    assert parsed.issuer.document_number == "12345678000190"
    assert parsed.issuer.legal_name == "AUTO PECAS MERIDIONAL LTDA"
    assert parsed.recipient.legal_name == "KMKC TRANSPORTES & TURISMO LTDA"
    assert parsed.operation_nature == "Venda de Mercadoria"
    assert parsed.total_amount == Decimal("3480.00")
    assert parsed.recipient.document_number == "09876543000121"
    assert parsed.total_amount == Decimal("3480.00")


def test_parse_pdf_danfe_extracts_cpf_and_foreign_recipient() -> None:
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(40, 800, "RECEBEMOS DE EBEN DECOR LTDA OS PRODUTOS CONSTANTES DA NOTA FISCAL INDICADA AO LADO")
    c.drawString(40, 780, "CHAVE DE ACESSO: 3526 1146 1094 4100 0127 5500 1000 0061 1117 9215 5298")
    c.drawString(40, 760, "CNPJ 46.109.441/0001-27")
    c.drawString(40, 740, "DESTINATARIO / REMETENTE")
    c.drawString(40, 725, "NOME / RAZAO SOCIAL")
    c.drawString(40, 710, "CRISTHIAN PEDRO YOVHIO ORTIZ")
    c.drawString(40, 695, "CNPJ / CPF")
    c.drawString(40, 680, "123.456.789-01")
    c.drawString(40, 660, "VALOR TOTAL DA NOTA: R$ 44.130,58")
    c.save()

    parsed = parse_pdf_invoice(buf.getvalue())
    assert parsed.issuer.legal_name == "EBEN DECOR LTDA"
    assert parsed.issuer.document_number == "46109441000127"
    assert parsed.recipient.legal_name == "CRISTHIAN PEDRO YOVHIO ORTIZ"
    assert parsed.recipient.document_number == "12345678901"
