#!/usr/bin/env python3
"""Controle do limite de faturamento do MEI.

Limites anuais (LC 238/2026): até 2026 R$ 81.000; 2027 R$ 110.000; 2028 em diante R$ 140.000.
No ano de abertura o limite é proporcional: limite/12 x meses de atividade.
Tolerância: excesso de até 20% (continua MEI no ano, desenquadra em janeiro seguinte);
acima de 20%, desenquadramento retroativo a janeiro ou à abertura.

Uso:
  python3 -I mei_limite.py --ano 2027 --faturamento 4500 8000 9200
  python3 -I mei_limite.py --ano 2027 --mes-abertura 7 --faturamento 9000 9500 10000
  (--json: envelope de diagnóstico; --faturamento: receita bruta de cada mês, a partir de janeiro ou do mês de abertura)
"""
import argparse
import json

LIMITES = {2026: 81000, 2027: 110000}
LIMITE_DEPOIS = 140000  # 2028 em diante


def limite_anual(ano):
    if ano <= 2026:
        return 81000
    return LIMITES.get(ano, LIMITE_DEPOIS)


def brl(v):
    s = f"{v:,.2f}"
    return "R$ " + s.replace(",", "X").replace(".", ",").replace("X", ".")


def analisar(ano, mes_abertura, faturamento):
    inicio = mes_abertura or 1
    meses_ativos = 12 - inicio + 1
    anual = limite_anual(ano)
    limite = anual / 12 * meses_ativos if mes_abertura else anual
    tolerancia = limite * 1.2
    total = sum(faturamento)
    n = len(faturamento)
    res = {"year": ano, "annual_limit": anual, "limit": round(limite, 2), "tolerance_20pct": round(tolerancia, 2),
           "monthly_average_allowed": round(limite / meses_ativos, 2), "active_months": meses_ativos,
           "billed": round(total, 2), "remaining": round(max(limite - total, 0), 2), "months_reported": n}
    diags = []
    acumulado, meses = 0, []
    for i, v in enumerate(faturamento):
        acumulado += v
        meses.append({"month": f"{inicio + i:02d}/{ano}", "value": v, "cumulative": round(acumulado, 2)})
    res["months"] = meses
    restantes = meses_ativos - n
    projecao = total
    if n and restantes:
        projecao = total + total / n * restantes
        res["projection"] = round(projecao, 2)
        if total <= limite < projecao:
            res["max_per_month_to_stay"] = round((limite - total) / restantes, 2)
    if total > tolerancia:
        res["scenario"] = "above_20pct"
        diags.append({"code": "MEI003", "severity": "error", "subject": f"faturamento {ano}",
                      "message": "Excesso ACIMA de 20%: desenquadramento retroativo a janeiro (ou à abertura)",
                      "evidence": f"{brl(total)} > {brl(tolerancia)}",
                      "fix": "Comunique o desenquadramento até o último dia útil do mês seguinte ao excesso e procure um contador"})
    elif total > limite:
        res["scenario"] = "up_to_20pct"
        diags.append({"code": "MEI002", "severity": "warning", "subject": f"faturamento {ano}",
                      "message": "Excesso de ATÉ 20%: continua MEI no ano; DAS complementar sobre o excesso; ME a partir de janeiro",
                      "evidence": f"{brl(total)} > {brl(limite)}",
                      "fix": "Comunique o desenquadramento em janeiro e procure um contador"})
    elif projecao > limite:
        res["scenario"] = "projection_over"
        diags.append({"code": "MEI001", "severity": "warning", "subject": f"faturamento {ano}",
                      "message": "Dentro do limite hoje, mas a projeção no ritmo atual passa dele",
                      "evidence": f"projeção {brl(projecao)} > {brl(limite)}",
                      "fix": f"Fature no máximo {brl(res.get('max_per_month_to_stay', 0))}/mês até dezembro ou planeje a migração para ME"})
    else:
        res["scenario"] = "within"
    return res, diags


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--ano", type=int, required=True)
    p.add_argument("--mes-abertura", type=int, default=0,
                   help="mês (1-12) em que o MEI foi aberto NESTE ano; omita se abriu em anos anteriores")
    p.add_argument("--faturamento", type=float, nargs="*", default=[])
    p.add_argument("--json", action="store_true", help="saída no envelope de diagnóstico padrão")
    a = p.parse_args()
    if a.mes_abertura and not 1 <= a.mes_abertura <= 12:
        p.error("--mes-abertura deve estar entre 1 e 12")
    meses_ativos = 12 - (a.mes_abertura or 1) + 1
    if len(a.faturamento) > meses_ativos:
        p.error(f"mais meses informados ({len(a.faturamento)}) do que meses de atividade ({meses_ativos})")
    res, diags = analisar(a.ano, a.mes_abertura, a.faturamento)
    if a.json:
        out = _envelope("mei_limite", diags, res)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["ok"] else 1
    print(f"Ano {a.ano}: limite anual {brl(res['annual_limit'])}" + (
        f" | abertura em {a.mes_abertura:02d}/{a.ano}: limite proporcional {brl(res['limit'])} ({meses_ativos} meses)"
        if a.mes_abertura else ""))
    print(f"Tolerância de 20%: até {brl(res['tolerance_20pct'])}")
    print(f"Média mensal permitida: {brl(res['monthly_average_allowed'])}")
    for m in res["months"]:
        marca = ""
        if m["cumulative"] > res["tolerance_20pct"]:
            marca = "  <- passou de 20%"
        elif m["cumulative"] > res["limit"]:
            marca = "  <- passou do limite"
        print(f"  {m['month']}: {brl(m['value']):>16}  acumulado {brl(m['cumulative']):>16}{marca}")
    if res["months"]:
        print(f"Faturado: {brl(res['billed'])} | falta para o limite: {brl(res['remaining'])}")
    if "projection" in res:
        print(f"Projeção no ritmo atual: {brl(res['projection'])}")
    if "max_per_month_to_stay" in res:
        print(f"Para fechar no limite, fature no máximo {brl(res['max_per_month_to_stay'])}/mês nos meses restantes.")
    textos = {"within": "CENÁRIO: dentro do limite.", }
    if diags:
        print("\n" + diags[0]["message"] + "\n→ " + diags[0].get("fix", ""))
    elif res["months"]:
        print("\n" + textos["within"])
    print("\nConfira as regras no Portal do Empreendedor; limites conforme LC 238/2026.")
    return 1 if any(d["severity"] == "error" for d in diags) else 0


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


if __name__ == "__main__":
    import sys
    sys.exit(main())
