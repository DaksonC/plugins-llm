#!/usr/bin/env python3
"""Checagem local de eventos/lotes do eSocial antes do envio.

Só lê arquivos. Uso:

    python3 -I esocial_lote_check.py pasta_ou_arquivos.xml [...] [--max-lote 50] [--json]

Para cada XML de evento: identifica o tipo (S-xxxx) pela tag do evento, confere o
formato do atributo Id, Ids duplicados, se há assinatura e se o evento é uma
retificação sem número de recibo. No conjunto: ordena por grupo de precedência
(tabelas → não periódicos → periódicos → fechamento) e aponta envio fora de ordem
e quantidade acima do limite por lote. Não valida contra o XSD nem regras de negócio.
"""
import json
import os
import re
import sys
from collections import Counter

# Tag raiz do evento -> código
TAGS = {
    "evtInfoEmpregador": "S-1000", "evtTabEstab": "S-1005", "evtTabRubrica": "S-1010",
    "evtTabLotacao": "S-1020", "evtTabProcesso": "S-1070",
    "evtRemun": "S-1200", "evtRmnRPPS": "S-1202", "evtBenPrRP": "S-1207", "evtPgtos": "S-1210",
    "evtComProd": "S-1260", "evtContratAvNP": "S-1270", "evtInfoComplPer": "S-1280",
    "evtReabreEvPer": "S-1298", "evtFechaEvPer": "S-1299",
    "evtAdmPrelim": "S-2190", "evtCdBenPrRP": "S-2400", "evtAdmissao": "S-2200",
    "evtAltCadastral": "S-2205", "evtAltContratual": "S-2206", "evtCAT": "S-2210",
    "evtMonit": "S-2220", "evtAfastTemp": "S-2230", "evtExpRisco": "S-2240",
    "evtReintegr": "S-2298", "evtDeslig": "S-2299", "evtTSVInicio": "S-2300",
    "evtTSVAltContr": "S-2306", "evtTSVTermino": "S-2399", "evtProcTrab": "S-2500",
    "evtContProc": "S-2501", "evtExclusao": "S-3000",
}

def grupo(cod):
    n = int(cod[2:])
    if cod == "S-1299":
        return 4, "fechamento"
    if cod == "S-1298":
        return 3, "reabertura"
    if 1000 <= n < 1100:
        return 0, "tabela"
    if 2000 <= n < 3000:
        return 1, "não periódico"
    if 1200 <= n < 1300:
        return 2, "periódico"
    return 1, "outro"

# ID + tpInsc(1) + nrInsc(14, aceita alfanumérico) + AAAAMMDDhhmmss(14) + sequencial(5)
ID_RX = re.compile(r'^ID[1-4][0-9A-Z]{14}\d{14}\d{5}$')


def coletar(alvos):
    for a in alvos:
        if os.path.isdir(a):
            for raiz, _, nomes in os.walk(a):
                for n in sorted(nomes):
                    if n.lower().endswith(".xml"):
                        yield os.path.join(raiz, n)
        elif a.lower().endswith(".xml"):
            yield a


def analisar(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        txt = f.read()
    tag = next((t for t in TAGS if re.search(rf"<(\w+:)?{t}\b", txt)), None)
    m = re.search(r'<(?:\w+:)?evt\w+[^>]*\bId="([^"]+)"', txt)
    return {
        "arquivo": path,
        "evento": TAGS.get(tag),
        "id": m.group(1) if m else None,
        "assinado": "SignatureValue" in txt,
        "retificacao": bool(re.search(r"<(?:\w+:)?indRetif>\s*2\s*<", txt)),
        "tem_recibo": bool(re.search(r"<(?:\w+:)?nrRecibo>\s*\S+\s*<", txt)),
    }

ES_RULES = [  # (trecho, código, correção)
    ("tipo de evento não reconhecido", "ESOC001", "Confira a tag raiz do evento contra o leiaute S-1.3"),
    ("Id do evento não encontrado", "ESOC002", "Inclua o atributo Id no elemento do evento"),
    ("fora do formato", "ESOC003", "Monte o Id: ID + tpInsc(1) + nrInsc(14) + AAAAMMDDhhmmss + sequencial(5)"),
    ("Id duplicado", "ESOC004", "Gere um Id único por evento (incremente o sequencial)"),
    ("sem assinatura", "ESOC005", "Assine cada evento (RSA-SHA256, certificado A1/A3) antes do envio"),
    ("sem nrRecibo", "ESOC006", "Informe o nrRecibo do evento original na retificação"),
    ("precedência", "ESOC007", "Envie tabelas, depois não periódicos, depois periódicos, em lotes separados"),
    ("S-1299", "ESOC008", "Envie o S-1299 sozinho, depois que os periódicos forem processados"),
    ("divida em lotes", "ESOC009", "Divida os eventos em lotes menores"),
]


def _diag(msg, sev):
    subj, sep, rest = msg.partition(": ")
    if not sep or " " in subj.strip():
        subj, rest = "lote", msg
    code, fix = next(((c, f) for k, c, f in ES_RULES if k in msg), ("ESOC099", ""))
    d = {"code": code, "severity": sev, "subject": subj, "message": rest}
    if fix:
        d["fix"] = fix
    return d


def _envelope(tool, diags, result=None):
    """Envelope de diagnóstico padrão (schemaVersion 1)."""
    e = sum(1 for d in diags if d["severity"] == "error")
    w = sum(1 for d in diags if d["severity"] == "warning")
    return {"schemaVersion": 1, "tool": tool, "ok": e == 0, "summary": {"errors": e, "warnings": w},
            "result": result or {}, "diagnostics": diags}


def main(argv):
    as_json = "--json" in argv
    argv = [a for a in argv if a != "--json"]
    if not argv:
        print(__doc__)
        return 2
    max_lote = 50
    if "--max-lote" in argv:
        i = argv.index("--max-lote")
        max_lote = int(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    evs = [analisar(p) for p in coletar(argv)]
    erros, avisos = [], []
    ids = Counter(e["id"] for e in evs if e["id"])
    for e in evs:
        nome = os.path.basename(e["arquivo"])
        if not e["evento"]:
            avisos.append(f"{nome}: tipo de evento não reconhecido")
        if not e["id"]:
            erros.append(f"{nome}: atributo Id do evento não encontrado")
        elif not ID_RX.match(e["id"]):
            erros.append(f"{nome}: Id '{e['id']}' fora do formato ID + tpInsc + nrInsc(14) + AAAAMMDDhhmmss + sequencial(5)")
        elif ids[e["id"]] > 1:
            erros.append(f"{nome}: Id duplicado '{e['id']}'")
        if not e["assinado"]:
            avisos.append(f"{nome}: sem assinatura (SignatureValue) — assine cada evento antes do envio")
        if e["retificacao"] and not e["tem_recibo"]:
            erros.append(f"{nome}: retificação (indRetif=2) sem nrRecibo do evento original")
    ordem = [grupo(e["evento"])[0] for e in evs if e["evento"]]
    for i in range(1, len(ordem)):
        if ordem[i] < ordem[i - 1]:
            avisos.append("ordem dos arquivos não respeita a precedência (tabelas → não periódicos → periódicos → fechamento); "
                          "envie grupos em lotes separados e na ordem")
            break
    if "S-1299" in [e["evento"] for e in evs] and len(evs) > 1:
        avisos.append("S-1299 (fechamento) junto com outros eventos: envie o fechamento sozinho, depois de todos os periódicos processados")
    if len(evs) > max_lote:
        avisos.append(f"{len(evs)} eventos: divida em lotes de no máximo {max_lote} (confira o limite no manual do desenvolvedor)")

    resumo = Counter(e["evento"] or "?" for e in evs)
    if as_json:
        diags = [_diag(e, "error") for e in erros] + [_diag(a, "warning") for a in avisos]
        print(json.dumps(_envelope("esocial_lote_check", diags, {"events": len(evs), "by_type": dict(sorted(resumo.items()))}),
                         ensure_ascii=False, indent=2))
        return 1 if erros else 0
    print(f"Eventos: {len(evs)}  |  " + ", ".join(f"{k}={v}" for k, v in sorted(resumo.items())))
    for e in erros:
        print(f"[ERRO ] {e}")
    for a in avisos:
        print(f"[AVISO] {a}")
    if not erros and not avisos:
        print("Nada encontrado nesta checagem local. Valide no XSD e na produção restrita.")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
