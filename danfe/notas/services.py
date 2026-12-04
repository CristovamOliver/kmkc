"""Leitura de DANFE em PDF digital (texto embutido). PDFs escaneados exigem OCR (veja README)."""
import re
from datetime import date, datetime, timedelta
from decimal import Decimal

import pdfplumber
from django.conf import settings


class DanfeError(Exception):
    pass


def brl(v):
    v = Decimal(v or 0)
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _data(txt):
    return datetime.strptime(txt, "%d/%m/%Y").date()


def ler_danfe(arquivo):
    with pdfplumber.open(arquivo) as pdf:
        texto = "\n".join((p.extract_text() or "") for p in pdf.pages)
    arquivo.seek(0)
    if not texto.strip():
        raise DanfeError("PDF escaneado sem texto. Ative o OCR ou cadastre manualmente.")

    chave = None
    for m in re.finditer(r"(?:\d\s?){44}", texto):
        digitos = re.sub(r"\D", "", m.group())
        if len(digitos) == 44:
            chave = digitos
            break
    if not chave:
        raise DanfeError("Chave de acesso (44 dígitos) não encontrada. Isso é uma DANFE?")

    numero = str(int(chave[25:34]))          # nNF
    cnpj_emit = chave[6:20]

    m = re.search(r"VALOR TOTAL DA NOTA\s*\n?\s*(?:R\$)?\s*([\d.]+,\d{2})", texto, re.I)
    valor = Decimal(m.group(1).replace(".", "").replace(",", ".")) if m else Decimal("0")

    m = re.search(r"DATA\s+(?:DA\s+)?EMISS[ÃA]O\s*\n?\s*(\d{2}/\d{2}/\d{4})", texto, re.I)
    emissao = _data(m.group(1)) if m else date.today()
    m = re.search(r"VENCIMENTO\s*:?\s*(\d{2}/\d{2}/\d{4})", texto, re.I)
    vencimento = _data(m.group(1)) if m else emissao + timedelta(days=30)

    meu = re.sub(r"\D", "", getattr(settings, "MINHA_EMPRESA_CNPJ", ""))
    tipo = "entrada" if meu and cnpj_emit == meu else "saida"

    if tipo == "saida":
        m = re.search(r"RECEBEMOS DE (.+?) OS PRODUTOS", texto, re.I | re.S)
        parceiro = m.group(1).strip() if m else texto.splitlines()[0]
    else:
        m = re.search(r"DESTINAT[ÁA]RIO\s*/\s*REMETENTE\s*\n?\s*NOME\s*/\s*RAZ[ÃA]O SOCIAL\s*\n?\s*(.+)", texto, re.I)
        parceiro = m.group(1).strip() if m else "Não identificado"

    return dict(chave_acesso=chave, numero=numero, valor=valor, data=emissao, vencimento=vencimento,
                tipo=tipo, parceiro=" ".join(parceiro.split())[:200])
