#!/usr/bin/env python3
"""Calculadora de preço e margem para marketplaces (Mercado Livre, Shopee, Amazon, Magalu...).

As taxas mudam com frequência: informe as do SEU anúncio, tiradas do simulador/central
do vendedor. Nenhuma taxa vem embutida aqui.

Preço mínimo para uma margem-alvo:
    python3 -I preco_marketplace.py preco --custo 30 --comissao 14 --fixa 4 --frete 0 \
        --imposto 6 --outros 1.5 --margem 15

Margem a um preço dado:
    python3 -I preco_marketplace.py margem --preco 79.90 --custo 30 --comissao 14 --fixa 4 \
        --frete 0 --imposto 6 --outros 1.5

Comparar faixas de preço (para achar "degraus" em que subir o preço reduz o lucro,
quando a taxa fixa ou o frete mudam por faixa): repita 'margem' com os valores de cada faixa.

Acrescente --json para o envelope de diagnóstico.

Parâmetros (percentuais sobre o preço de venda; valores em R$):
  --custo     custo do produto + embalagem (R$)
  --comissao  comissão do marketplace (%)
  --fixa      taxa fixa por item ou custo operacional (R$)
  --frete     parte do frete paga pelo vendedor (R$)
  --imposto   imposto sobre a venda (%), ex.: alíquota do Simples Nacional
  --outros    outros % sobre a venda (antecipação, ads, cupom)
  --margem    margem líquida desejada (% do preço)
"""
import argparse
import json
import sys


def calc_preco(a):
    perc = (a.comissao + a.imposto + a.outros + a.margem) / 100
    if perc >= 1:
        return None
    return (a.custo + a.fixa + a.frete) / (1 - perc)


def decompor(preco, a):
    comissao = preco * a.comissao / 100
    imposto = preco * a.imposto / 100
    outros = preco * a.outros / 100
    lucro = preco - a.custo - a.fixa - a.frete - comissao - imposto - outros
    return {"price": round(preco, 2), "commission": round(comissao, 2), "fixed_fee": a.fixa, "shipping": a.frete,
            "tax": round(imposto, 2), "other": round(outros, 2), "cost": a.custo, "profit": round(lucro, 2),
            "margin_pct": round(lucro / preco * 100, 2) if preco else None,
            "markup": round(preco / a.custo, 2) if a.custo else None}


def mostrar(r):
    linhas = [("Preço de venda", r["price"]), ("(-) Comissão", r["commission"]), ("(-) Taxa fixa/operacional", r["fixed_fee"]),
              ("(-) Frete do vendedor", r["shipping"]), ("(-) Imposto", r["tax"]), ("(-) Outros", r["other"]),
              ("(-) Custo do produto", r["cost"]), ("= Lucro líquido", r["profit"])]
    for nome, v in linhas:
        print(f"{nome:28} R$ {v:10.2f}")
    print(f"{'Margem líquida':28} {r['margin_pct']:10.1f}%")
    if r["markup"]:
        print(f"{'Markup sobre o custo':28} {r['markup']:10.2f}x")
    if r["profit"] < 0:
        print("ATENÇÃO: prejuízo neste preço.")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("modo", choices=["preco", "margem"])
    for nome in ("custo", "comissao", "fixa", "frete", "imposto", "outros", "margem", "preco"):
        p.add_argument(f"--{nome}", type=float, default=0.0)
    p.add_argument("--json", action="store_true", help="saída no envelope de diagnóstico padrão")
    a = p.parse_args()
    diags, res = [], {"mode": a.modo, "inputs": {k: getattr(a, k) for k in ("custo", "comissao", "fixa", "frete",
                                                                           "imposto", "outros", "margem", "preco")}}
    if a.modo == "preco":
        preco = calc_preco(a)
        if preco is None:
            diags.append({"code": "PRC002", "severity": "error", "subject": "percentuais",
                          "message": "Comissão + imposto + outros + margem somam 100% ou mais: margem impossível",
                          "fix": "Reduza a margem-alvo ou reveja as taxas informadas"})
        else:
            res["breakdown"] = decompor(preco, a)
    else:
        if a.preco <= 0:
            diags.append({"code": "PRC003", "severity": "error", "subject": "--preco", "message": "Informe --preco maior que zero"})
        else:
            res["breakdown"] = decompor(a.preco, a)
    b = res.get("breakdown")
    if b and b["profit"] < 0:
        diags.append({"code": "PRC001", "severity": "warning", "subject": f"preço R$ {b['price']:.2f}",
                      "message": "Prejuízo neste preço", "evidence": f"lucro R$ {b['profit']:.2f}",
                      "fix": "Suba o preço, reduza custos ou avalie kit/combo"})
    if a.json:
        out = _envelope("preco_marketplace", diags, res)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0 if out["ok"] else 1
    erros = [d for d in diags if d["severity"] == "error"]
    if erros:
        print(erros[0]["message"])
        return 1
    if a.modo == "preco":
        print(f"Preço mínimo para {a.margem:.1f}% de margem: R$ {b['price']:.2f}\n")
    mostrar(b)
    if a.modo == "preco":
        print("\nConfira no simulador do marketplace: a taxa fixa e o frete podem mudar de faixa com esse preço.")
    return 0


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


if __name__ == "__main__":
    sys.exit(main())
