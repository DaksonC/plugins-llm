#!/usr/bin/env python3
"""Validador estrutural de arquivos CNAB 240 e CNAB 400 (remessa ou retorno).

Só lê o arquivo. Uso:

    python3 -I cnab_check.py arquivo.rem [--layout 240|400] [--linha N]

Confere o que vale para qualquer banco: tamanho de cada linha, quebra de linha,
caracteres fora do ASCII, ordem dos tipos de registro, sequenciais e os totais
dos trailers. NÃO confere regras específicas do banco (carteira, nosso número,
códigos de movimento): para isso use o manual do banco.

--linha N mostra a linha N com régua de posições, para conferir campo a campo.
"""
import json
import re
import sys
from collections import Counter


def ler(path):
    with open(path, "rb") as f:
        raw = f.read()
    crlf = raw.count(b"\r\n")
    lf = raw.count(b"\n") - crlf
    text = raw.decode("latin-1")
    linhas = text.replace("\r\n", "\n").split("\n")
    if linhas and linhas[-1] == "":
        linhas.pop()
    return raw, linhas, crlf, lf


def regua(linha, n):
    print(f"Linha {n} ({len(linha)} posições)")
    for ini in range(0, len(linha), 60):
        trecho = linha[ini:ini + 60]
        print(f"{ini + 1:>4}  " + "".join(str((ini + i + 1) % 10) for i in range(len(trecho))))
        print("      " + trecho.replace(" ", "·"))


def check_240(linhas, erros, avisos):
    tipos = [l[7:8] if len(l) >= 8 else "?" for l in linhas]
    if tipos[0] != "0":
        erros.append("linha 1: primeiro registro deve ser header de arquivo (tipo 0, posição 8)")
    if tipos[-1] != "9":
        erros.append(f"linha {len(linhas)}: último registro deve ser trailer de arquivo (tipo 9)")
    lotes = 0
    em_lote = False
    lote_atual = None
    qtd_lote = 0
    seq_esperado = 1
    segmentos = Counter()
    for i, l in enumerate(linhas, 1):
        t = tipos[i - 1]
        lote = l[3:7]
        if t == "1":
            if em_lote:
                erros.append(f"linha {i}: header de lote sem trailer do lote anterior")
            em_lote, lote_atual, qtd_lote, seq_esperado = True, lote, 1, 1
            lotes += 1
            if not lote.isdigit() or int(lote) != lotes:
                avisos.append(f"linha {i}: número do lote '{lote}' (esperado {lotes:04d}, posições 4-7)")
        elif t == "3":
            if not em_lote:
                erros.append(f"linha {i}: detalhe (tipo 3) fora de lote")
                continue
            qtd_lote += 1
            if lote != lote_atual:
                erros.append(f"linha {i}: lote '{lote}' difere do header de lote '{lote_atual}'")
            seq = l[8:13]
            if not seq.isdigit() or int(seq) != seq_esperado:
                erros.append(f"linha {i}: sequencial no lote '{seq}' (esperado {seq_esperado:05d}, posições 9-13)")
            seq_esperado += 1
            seg = l[13:14]
            segmentos[seg] += 1
        elif t == "5":
            if not em_lote:
                erros.append(f"linha {i}: trailer de lote sem header de lote")
                continue
            qtd_lote += 1
            declarado = l[17:23]
            if not declarado.isdigit() or int(declarado) != qtd_lote:
                erros.append(f"linha {i}: trailer de lote declara {declarado!r} registros, contados {qtd_lote} "
                             "(header + detalhes + trailer; posições 18-23)")
            em_lote = False
        elif t in ("0", "9"):
            if t == "9" and i != len(linhas):
                erros.append(f"linha {i}: trailer de arquivo antes do fim")
        else:
            erros.append(f"linha {i}: tipo de registro desconhecido '{t}' (posição 8)")
    if em_lote:
        erros.append("arquivo termina com lote aberto (falta trailer de lote, tipo 5)")
    tr = linhas[-1]
    if tipos[-1] == "9":
        q_lotes, q_regs = tr[17:23], tr[23:29]
        if not q_lotes.isdigit() or int(q_lotes) != lotes:
            erros.append(f"trailer de arquivo: quantidade de lotes {q_lotes!r}, contados {lotes} (posições 18-23)")
        if not q_regs.isdigit() or int(q_regs) != len(linhas):
            erros.append(f"trailer de arquivo: quantidade de registros {q_regs!r}, contados {len(linhas)} (posições 24-29)")
    bancos = {l[0:3] for l in linhas}
    if len(bancos) > 1:
        avisos.append(f"códigos de banco diferentes nas posições 1-3: {sorted(bancos)}")
    return lotes, segmentos


def check_400(linhas, erros, avisos):
    tipos = Counter(l[0:1] for l in linhas)
    if linhas[0][0:1] != "0":
        erros.append("linha 1: header deve começar com '0'")
    if linhas[-1][0:1] != "9":
        erros.append(f"linha {len(linhas)}: trailer deve começar com '9'")
    for i, l in enumerate(linhas, 1):
        seq = l[394:400]
        if not seq.isdigit() or int(seq) != i:
            erros.append(f"linha {i}: sequencial {seq!r} (esperado {i:06d}, posições 395-400)")
    return tipos

CNAB_RULES = [  # (trecho da mensagem, código, correção)
    ("não é 240 nem 400", "CNAB010", "Gere o arquivo com 240 ou 400 posições por linha, conforme o layout do banco"),
    ("posições (esperado", "CNAB001", "Ajuste a linha para o tamanho exato do layout (complete com brancos/zeros conforme o campo)"),
    ("fora do ASCII", "CNAB002", "Remova acentos e ç (normalize para ASCII maiúsculo)"),
    ("quebras de linha", "CNAB003", "Use CRLF em todas as linhas"),
    ("sem quebra de linha", "CNAB011", "Confira no manual do banco se a última linha leva CRLF"),
    ("sequencial", "CNAB006", "Renumere o sequencial conforme o layout"),
    ("declara", "CNAB007", "Recalcule a quantidade de registros no trailer"),
    ("quantidade de", "CNAB007", "Recalcule os totais do trailer de arquivo"),
    ("desconhecido", "CNAB008", "Corrija o tipo de registro (posição 8 no CNAB 240)"),
    ("códigos de banco", "CNAB009", "Use o mesmo código de banco em todas as linhas"),
    ("lote", "CNAB005", "Feche cada lote com trailer (tipo 5) e numere os lotes em ordem"),
    ("header", "CNAB004", "O arquivo começa com header (tipo 0) e termina com trailer (tipo 9)"),
    ("trailer", "CNAB004", "O arquivo começa com header (tipo 0) e termina com trailer (tipo 9)"),
]


def _diag(msg, sev):
    subj, _, rest = msg.partition(": ") if re.match(r"^(linha \d+|trailer de arquivo|arquivo)", msg) else ("arquivo", "", msg)
    code, fix = next(((c, f) for k, c, f in CNAB_RULES if k in msg), ("CNAB099", ""))
    d = {"code": code, "severity": sev, "subject": subj, "message": rest or msg}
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
    path = argv[0]
    layout = None
    linha_ver = None
    if "--layout" in argv:
        layout = int(argv[argv.index("--layout") + 1])
    if "--linha" in argv:
        linha_ver = int(argv[argv.index("--linha") + 1])
    raw, linhas, crlf, lf = ler(path)
    if not linhas:
        if as_json:
            print(json.dumps(_envelope("cnab_check", [{"code": "CNAB000", "severity": "error", "subject": path,
                                                         "message": "arquivo vazio"}]), ensure_ascii=False))
        else:
            print("arquivo vazio")
        return 1
    if linha_ver:
        regua(linhas[linha_ver - 1], linha_ver)
        return 0
    tamanhos = Counter(len(l) for l in linhas)
    if layout is None:
        layout = tamanhos.most_common(1)[0][0]
    erros, avisos = [], []
    if layout not in (240, 400):
        erros.append(f"tamanho de linha predominante {layout}: não é 240 nem 400")
    for i, l in enumerate(linhas, 1):
        if len(l) != layout:
            erros.append(f"linha {i}: {len(l)} posições (esperado {layout})")
        fora = sorted({c for c in l if ord(c) > 126 or (ord(c) < 32)})
        if fora:
            avisos.append(f"linha {i}: caracteres fora do ASCII básico {fora!r} (acentos/ç costumam ser rejeitados)")
    if crlf and lf:
        erros.append(f"quebras de linha misturadas: {crlf} CRLF e {lf} LF")
    elif lf and not crlf:
        avisos.append("quebras de linha LF; vários bancos exigem CRLF")
    if not raw.endswith(b"\n"):
        avisos.append("última linha sem quebra de linha (alguns bancos exigem, outros rejeitam; confira o manual)")

    info = {"file": path, "layout": layout, "lines": len(linhas), "bank": linhas[0][0:3]}
    if layout == 240:
        lotes, segs = check_240(linhas, erros, avisos)
        info.update({"batches": lotes, "segments": dict(sorted(segs.items())), "operation": linhas[0][142:143]})
    elif layout == 400:
        tipos = check_400(linhas, erros, avisos)
        info["record_types"] = dict(sorted(tipos.items()))
    if as_json:
        diags = [_diag(e, "error") for e in erros] + [_diag(a, "warning") for a in avisos]
        print(json.dumps(_envelope("cnab_check", diags, info), ensure_ascii=False, indent=2))
        return 1 if erros else 0
    print(f"Arquivo: {path}")
    print(f"Layout: CNAB {layout}  |  linhas: {len(linhas)}  |  banco (pos. 1-3): {info['bank']}")
    if layout == 240:
        print(f"Lotes: {info['batches']}  |  segmentos: {info['segments']}")
        print(f"Header de arquivo, código remessa/retorno (pos. 143): {info['operation']!r} (1 = remessa, 2 = retorno)")
    elif layout == 400:
        print(f"Tipos de registro (pos. 1): {info['record_types']}")
    print()
    for e in erros[:200]:
        print(f"[ERRO ] {e}")
    for a in avisos[:200]:
        print(f"[AVISO] {a}")
    if not erros and not avisos:
        print("Estrutura OK. Confira agora as regras do banco (manual) e homologue.")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
