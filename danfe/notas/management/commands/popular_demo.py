from datetime import date
from django.core.management.base import BaseCommand
from notas.models import NotaFiscal

DADOS = [
    ((2026,12,5), "Empresa ABC Ltda", "000123", "2500.00", "entrada", "pago", (2026,12,10)),
    ((2026,12,4), "Fornecedor XYZ S.A.", "000456", "1800.00", "saida", "pendente", (2026,12,9)),
    ((2026,12,3), "Cliente Silva ME", "000789", "950.00", "entrada", "pago", (2026,12,8)),
    ((2026,12,1), "Tech Distribuidora", "000321", "4000.00", "saida", "vencido", (2026,12,5)),
    ((2026,11,28), "Empresa ABC Ltda", "000654", "3648.00", "entrada", "pago", (2026,12,3)),
]

class Command(BaseCommand):
    help = "Cria as 5 notas de exemplo do protótipo."
    def handle(self, *a, **k):
        NotaFiscal.objects.filter(chave_acesso__isnull=True, arquivo="").delete()
        for d, p, n, v, t, s, venc in DADOS:
            NotaFiscal.objects.create(data=date(*d), parceiro=p, numero=n, valor=v, tipo=t, status=s, vencimento=date(*venc))
        self.stdout.write("Dados de exemplo criados.")
