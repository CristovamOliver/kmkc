import json
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError
from django.db.models import Sum
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import NotaFiscal
from .services import DanfeError, brl, ler_danfe

DIAS = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]


def _semana(deslocamento=0):
    hoje = timezone.localdate()
    ini = hoje - timedelta(days=hoje.weekday()) - timedelta(weeks=deslocamento)
    return ini, ini + timedelta(days=6)


def _soma(qs, tipo):
    return qs.filter(tipo=tipo).aggregate(s=Sum("valor"))["s"] or Decimal("0")


def _pct(atual, anterior):
    if not anterior:
        return 0
    return round((float(atual) - float(anterior)) / float(anterior) * 100)


def _delta(valor, sufixo="%"):
    return {"txt": f"{valor:+d}{sufixo}", "up": valor >= 0}


def _dados_semana():
    NotaFiscal.atualizar_vencidas()
    ini, fim = _semana()
    pini, pfim = _semana(1)
    atual = NotaFiscal.objects.filter(data__range=(ini, fim))
    ant = NotaFiscal.objects.filter(data__range=(pini, pfim))
    ent, sai = _soma(atual, "entrada"), _soma(atual, "saida")
    pend, pend_ant = atual.filter(status="pendente").count(), ant.filter(status="pendente").count()
    return dict(ini=ini, fim=fim, ent=ent, sai=sai, saldo=ent - sai,
                d_ent=_pct(ent, _soma(ant, "entrada")), d_sai=_pct(sai, _soma(ant, "saida")),
                n=atual.count(), d_n=atual.count() - ant.count(), pend=pend, d_pend=pend - pend_ant)


def _ctx_cards(d):
    return {"d": d, "ent": brl(d["ent"]), "sai": brl(d["sai"]), "saldo": brl(d["saldo"]),
            "d_ent": _delta(d["d_ent"]), "d_sai": _delta(d["d_sai"]),
            "d_n": _delta(d["d_n"], " novas nesta semana"), "d_pend": _delta(d["d_pend"])}


def dashboard(request):
    d = _dados_semana()
    ctx = _ctx_cards(d)
    meses = ["Janeiro","Fevereiro","Março","Abril","Maio","Junho","Julho","Agosto","Setembro","Outubro","Novembro","Dezembro"]
    ctx["semana"] = f"{d['ini'].day} a {d['fim'].day} de {meses[d['fim'].month - 1]} de {d['fim'].year}"
    return render(request, "notas/dashboard.html", ctx)


def cards(request):
    return render(request, "notas/_cards.html", _ctx_cards(_dados_semana()))


def resumo(request):
    return render(request, "notas/_resumo.html", _ctx_cards(_dados_semana()))


@require_POST
def upload(request):
    resultados = []
    for f in request.FILES.getlist("arquivo"):
        if not f.name.lower().endswith(".pdf"):
            resultados.append({"ok": False, "nome": f.name, "msg": "Envie um arquivo PDF."})
            continue
        try:
            dados = ler_danfe(f)
            NotaFiscal.objects.create(arquivo=f, status="pendente", **dados)
            resultados.append({"ok": True, "nome": f.name,
                               "msg": f"NF {dados['numero']} · {brl(dados['valor'])} importada."})
        except DanfeError as e:
            resultados.append({"ok": False, "nome": f.name, "msg": str(e)})
        except IntegrityError:
            resultados.append({"ok": False, "nome": f.name, "msg": "Esta nota já foi importada."})
        except Exception:
            resultados.append({"ok": False, "nome": f.name, "msg": "Não foi possível ler o PDF."})
    resp = render(request, "notas/_upload_msg.html", {"resultados": resultados})
    resp["HX-Trigger"] = "notaCriada"
    return resp


def api_notas(request):
    NotaFiscal.atualizar_vencidas()
    return JsonResponse([{
        "id": n.id, "data": n.data.isoformat(), "parceiro": n.parceiro, "numero": n.numero,
        "valor": float(n.valor), "tipo": n.tipo, "status": n.status,
        "vencimento": n.vencimento.isoformat(), "arquivo": n.arquivo.url if n.arquivo else "",
    } for n in NotaFiscal.objects.all()], safe=False)


@require_POST
def api_editar(request, pk):
    corpo = json.loads(request.body)
    n = NotaFiscal.objects.get(pk=pk)
    for campo in ("parceiro", "numero", "valor", "status"):
        if campo in corpo:
            setattr(n, campo, corpo[campo])
    n.save()
    return JsonResponse({"ok": True})


def api_fluxo(request):
    ini, _ = _semana()
    ent, sai, rot = [], [], []
    for i in range(7):
        dia = ini + timedelta(days=i)
        qs = NotaFiscal.objects.filter(data=dia)
        ent.append(float(_soma(qs, "entrada")))
        sai.append(float(_soma(qs, "saida")))
        rot.append(f"{DIAS[i]} {dia:%d/%m}")
    return JsonResponse({"labels": rot, "entradas": ent, "saidas": sai})


@require_POST
def assistente(request):
    pergunta = request.POST.get("pergunta", "")
    q, d = pergunta.lower(), _dados_semana()
    if "receb" in q:
        r = f"Nesta semana recebemos {brl(d['ent'])}."
    elif "vencid" in q:
        v = NotaFiscal.objects.filter(status="vencido")
        r = "Notas vencidas: " + (", ".join(f"{n.numero} ({brl(n.valor)})" for n in v[:5]) or "nenhuma.")
    elif "saldo" in q:
        hoje = timezone.localdate()
        mes = NotaFiscal.objects.filter(data__year=hoje.year, data__month=hoje.month)
        r = f"O saldo do mês é {brl(_soma(mes, 'entrada') - _soma(mes, 'saida'))}."
    else:
        r = "Posso responder sobre recebimentos da semana, notas vencidas e saldo do mês."
    return render(request, "notas/_chat_msg.html", {"pergunta": pergunta, "resposta": r})
