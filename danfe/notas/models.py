from django.db import models
from django.utils import timezone


class NotaFiscal(models.Model):
    TIPOS = [("entrada", "Entrada"), ("saida", "Saída")]
    STATUS = [("pago", "Pago"), ("pendente", "Pendente"), ("vencido", "Vencido")]

    data = models.DateField("Data de emissão")
    parceiro = models.CharField("Cliente / Fornecedor", max_length=200)
    numero = models.CharField("Número da nota", max_length=20)
    valor = models.DecimalField(max_digits=14, decimal_places=2)
    tipo = models.CharField(max_length=10, choices=TIPOS)
    status = models.CharField(max_length=10, choices=STATUS, default="pendente")
    vencimento = models.DateField()
    chave_acesso = models.CharField(max_length=44, unique=True, null=True, blank=True)
    arquivo = models.FileField(upload_to="danfe/%Y/%m/", blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-data", "-id"]

    def __str__(self):
        return f"NF {self.numero} - {self.parceiro}"

    @classmethod
    def atualizar_vencidas(cls):
        cls.objects.filter(status="pendente", vencimento__lt=timezone.localdate()).update(status="vencido")
