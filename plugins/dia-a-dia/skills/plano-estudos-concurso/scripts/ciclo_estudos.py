#!/usr/bin/env python3
"""Distribui horas de estudo entre as matérias de um concurso e monta um ciclo de estudos.

CSV (com cabeçalho): materia,questoes,peso,dominio,dificuldade
  questoes    = nº de questões da matéria no edital
  peso        = peso de cada questão (1 se o edital não diferencia)
  dominio     = quanto você já sabe (1 = nada, 5 = domina)
  dificuldade = quão difícil é para você (1 = fácil, 5 = muito difícil)
Opcional: coluna 'eliminatoria' com 1 para matérias com nota mínima.

Uso:
  python3 -I ciclo_estudos.py materias.csv --horas-semana 15 --semanas 16 [--sessao 1.0] [--revisao 0.25] [--json]
"""
import argparse
import json
import csv
import math
import sys


def ler(caminho):
    with open(caminho, newline="", encoding="utf-8-sig") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        raise ValueError("CSV vazio.")
    obrig = {"materia", "questoes", "peso", "dominio", "dificuldade"}
    faltam = obrig - set(k.strip().lower() for k in linhas[0])
    if faltam:
        raise ValueError(f"Colunas faltando: {', '.join(sorted(faltam))}")
    mats = []
    for n, l in enumerate(linhas, 2):
        l = {k.strip().lower(): (v or "").strip() for k, v in l.items()}
        try:
            q, p = float(l["questoes"]), float(l["peso"])
            dom, dif = int(l["dominio"]), int(l["dificuldade"])
        except ValueError:
            raise ValueError(f"Linha {n}: valores numéricos inválidos.")
        if not (1 <= dom <= 5 and 1 <= dif <= 5):
            raise ValueError(f"Linha {n}: dominio e dificuldade devem ir de 1 a 5.")
        elim = l.get("eliminatoria", "") in ("1", "sim", "s", "true")
        mats.append({"materia": l["materia"], "pontos": q * p, "dom": dom, "dif": dif, "elim": elim})
    return mats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--horas-semana", type=float, required=True)
    ap.add_argument("--semanas", type=int, default=0, help="semanas até a prova (opcional)")
    ap.add_argument("--sessao", type=float, default=1.0, help="duração de cada sessão do ciclo, em horas")
    ap.add_argument("--revisao", type=float, default=0.25, help="fração do tempo reservada para revisão")
    ap.add_argument("--json", action="store_true", help="saída no envelope de diagnóstico padrão")
    a = ap.parse_args()
    try:
        if not 0 <= a.revisao < 1:
            raise ValueError("--revisao deve estar entre 0 e 1.")
        mats = ler(a.csv)
    except (ValueError, OSError) as ex:
        if a.json:
            print(json.dumps(_envelope("ciclo_estudos", [{"code": "CICLO001", "severity": "error", "subject": a.csv,
                                                           "message": str(ex),
                                                           "fix": "Use o CSV materia,questoes,peso,dominio,dificuldade"}]),
                             ensure_ascii=False, indent=2))
        else:
            print(ex)
        return 2
    total_pontos = sum(m["pontos"] for m in mats)
    for m in mats:
        lacuna = 6 - m["dom"]               # 5..1
        fator = lacuna * (0.6 + 0.1 * m["dif"])  # dificuldade pesa menos que lacuna
        if m["elim"]:
            fator *= 1.2
        m["score"] = (m["pontos"] / total_pontos) * fator
        m["pct_prova"] = m["pontos"] / total_pontos * 100
    # piso: nenhuma matéria fica abaixo de 4% do tempo (evita abandonar matéria)
    soma = sum(m["score"] for m in mats)
    for m in mats:
        m["score"] = max(m["score"], 0.04 * soma)
    soma = sum(m["score"] for m in mats)
    horas_estudo = a.horas_semana * (1 - a.revisao)
    for m in mats:
        m["pct"] = m["score"] / soma * 100
        m["h"] = horas_estudo * m["score"] / soma
        m["sessoes"] = max(1, round(m["h"] / a.sessao))

    mats.sort(key=lambda m: -m["pct"])
    # Ciclo: intercala matérias distribuindo sessões (round-robin ponderado)
    restante = {m["materia"]: m["sessoes"] for m in mats}
    ciclo, ultima = [], None
    while any(restante.values()):
        candidatos = sorted((v, k) for k, v in restante.items() if v > 0 and k != ultima)
        if not candidatos:
            candidatos = [(restante[ultima], ultima)]
        _, escolhida = candidatos[-1]
        ciclo.append(escolhida)
        restante[escolhida] -= 1
        ultima = escolhida
    if a.json:
        diags = [{"code": "CICLO002", "severity": "warning", "subject": m["materia"],
                  "message": "Matéria no piso de 4% do tempo; confirme se o domínio informado está certo"}
                 for m in mats if m["pct"] < 4.05]
        res = {"hours_per_week": a.horas_semana, "review_hours": round(a.horas_semana * a.revisao, 2),
               "subjects": [{"name": m["materia"], "exam_pct": round(m["pct_prova"], 1), "time_pct": round(m["pct"], 1),
                             "hours_week": round(m["h"], 2), "sessions": m["sessoes"], "eliminatory": m["elim"]}
                            for m in mats],
               "cycle": ciclo, "session_hours": a.sessao}
        if a.semanas:
            res["weeks"] = a.semanas
            res["total_hours"] = a.horas_semana * a.semanas
        print(json.dumps(_envelope("ciclo_estudos", diags, res), ensure_ascii=False, indent=2))
        return 0
    print(f"{'Matéria':30} {'% prova':>8} {'Dom':>4} {'Dif':>4} {'% tempo':>8} {'h/sem':>6} {'sessões':>8}")
    for m in mats:
        nome = m["materia"] + (" *" if m["elim"] else "")
        print(f"{nome[:30]:30} {m['pct_prova']:7.1f}% {m['dom']:4d} {m['dif']:4d} {m['pct']:7.1f}% {m['h']:6.1f} {m['sessoes']:8d}")
    print(f"\nRevisão e questões mistas: {a.horas_semana * a.revisao:.1f} h/semana ({a.revisao:.0%})")
    if any(m["elim"] for m in mats):
        print("* matéria com nota mínima eliminatória (prioridade aumentada em 20%)")

    print(f"\nCiclo de estudos ({len(ciclo)} sessões de {a.sessao:g} h; recomece ao terminar):")
    for i, m in enumerate(ciclo, 1):
        print(f"  {i:2d}. {m}")

    if a.semanas:
        h_total = a.horas_semana * a.semanas
        print(f"\nAté a prova: {a.semanas} semanas, ~{h_total:.0f} h no total; ~{math.ceil(len(ciclo) and h_total / (len(ciclo) * a.sessao))} voltas no ciclo.")
        if a.semanas >= 6:
            print("Fases: teoria forte até ~60% do prazo; depois mais questões e simulados; últimas 2-4 semanas só revisão.")
    print("\nReavalie domínio a cada 2-3 semanas (simulados) e rode de novo.")
    return 0


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


if __name__ == "__main__":
    sys.exit(main())
